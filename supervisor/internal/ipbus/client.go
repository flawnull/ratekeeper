package ipbus

import (
	"context"
	"errors"
	"fmt"
	"net"
	"sync"
	"syscall"
	"time"
)

// ErrTimeout reports that no reply arrived after every retry.
var ErrTimeout = errors.New("IPbus target did not reply")

// BusError is a transaction the target answered with an error info code.
type BusError struct {
	Info    InfoCode
	Address uint32
	Done    int // words completed before the error
}

func (e *BusError) Error() string {
	return fmt.Sprintf("IPbus %s at address %#x after %d words", e.Info, e.Address, e.Done)
}

// Options configures a Client.
type Options struct {
	Timeout time.Duration // per attempt
	Retries int           // attempts after the first
	// Untracked sends every packet with ID 0, which the target executes
	// without the reliability mechanism. IPbus 2.0 assumes one tracked client
	// per target (uHAL's ControlHub multiplexes them); a second, read-only
	// observer uses ID 0 so that it does not disturb the first one's
	// sequence. Retries resend the same packet, so use it only for reads.
	Untracked bool
}

// DefaultOptions suit a target on the same host or network.
var DefaultOptions = Options{Timeout: 200 * time.Millisecond, Retries: 4}

// Stats counts what the reliability mechanism had to do.
type Stats struct {
	Packets         uint64
	Timeouts        uint64
	Retransmissions uint64 // request lost: sent again
	ResendRequests  uint64 // reply lost: fetched from the target's cache
	StaleReplies    uint64 // late replies to earlier packets, ignored
}

// Client talks to one IPbus 2.0 target. It is safe for concurrent use;
// packets are sent one at a time.
//
// Every control packet carries the next packet ID the target expects. If a
// reply does not arrive, the client asks the target for its status: if the
// target still expects the same ID, the request was lost and is sent again;
// if it expects the next one, only the reply was lost and a resend request
// fetches it from the target's cache. Either way the packet is executed
// exactly once, so a write is never applied twice.
type Client struct {
	mu     sync.Mutex
	conn   *net.UDPConn
	opts   Options
	nextID uint16
	txID   uint16
	stats  Stats
}

// Dial connects to a target at host:port and synchronises packet IDs with it.
func Dial(ctx context.Context, address string, opts Options) (*Client, error) {
	raddr, err := net.ResolveUDPAddr("udp", address)
	if err != nil {
		return nil, fmt.Errorf("resolve %s: %w", address, err)
	}
	conn, err := net.DialUDP("udp", nil, raddr)
	if err != nil {
		return nil, fmt.Errorf("dial %s: %w", address, err)
	}
	c := &Client{conn: conn, opts: opts}
	if opts.Untracked {
		return c, nil
	}
	if err := c.Resync(ctx); err != nil {
		_ = conn.Close()
		return nil, err
	}
	return c, nil
}

// Close releases the socket.
func (c *Client) Close() error {
	if err := c.conn.Close(); err != nil {
		return fmt.Errorf("close: %w", err)
	}
	return nil
}

// Stats returns a copy of the counters.
func (c *Client) Stats() Stats {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.stats
}

// StatusReply is the target's answer to a status request.
type StatusReply struct {
	MTUBytes        uint32
	ResponseBuffers uint32
	NextExpectedID  uint16
}

// Resync asks the target which packet ID it expects next, for example after
// the target restarted.
func (c *Client) Resync(ctx context.Context) error {
	c.mu.Lock()
	defer c.mu.Unlock()
	s, err := c.status(ctx)
	if err != nil {
		return err
	}
	c.nextID = s.NextExpectedID
	return nil
}

func (c *Client) status(ctx context.Context) (StatusReply, error) {
	req := make([]uint32, 16)
	req[0] = PacketHeader{ID: 0, Type: Status}.Encode()
	for attempt := 0; attempt <= c.opts.Retries; attempt++ {
		words, err := c.exchange(ctx, req, func(w []uint32) bool {
			h, err := DecodePacketHeader(w[0])
			return err == nil && h.Type == Status && len(w) == 16
		})
		if errors.Is(err, ErrTimeout) {
			continue
		}
		if err != nil {
			return StatusReply{}, err
		}
		next, err := DecodePacketHeader(words[3])
		if err != nil {
			return StatusReply{}, err
		}
		return StatusReply{MTUBytes: words[1], ResponseBuffers: words[2], NextExpectedID: next.ID}, nil
	}
	return StatusReply{}, fmt.Errorf("status request: %w", ErrTimeout)
}

// exchange sends one datagram and waits for a reply that `accept` takes,
// ignoring others. It returns ErrTimeout if none arrives in time.
func (c *Client) exchange(ctx context.Context, req []uint32, accept func([]uint32) bool) ([]uint32, error) {
	deadline := time.Now().Add(c.opts.Timeout)
	if d, ok := ctx.Deadline(); ok && d.Before(deadline) {
		deadline = d
	}
	if err := c.conn.SetDeadline(deadline); err != nil {
		return nil, fmt.Errorf("set deadline: %w", err)
	}
	c.stats.Packets++
	if _, err := c.conn.Write(toBytes(req)); err != nil {
		return nil, fmt.Errorf("send: %w", err)
	}
	buf := make([]byte, 9000)
	for {
		n, err := c.conn.Read(buf)
		var nerr net.Error
		// A target whose process has gone answers with ICMP port unreachable,
		// which a connected UDP socket reports as ECONNREFUSED: no reply.
		if (errors.As(err, &nerr) && nerr.Timeout()) || errors.Is(err, syscall.ECONNREFUSED) {
			c.stats.Timeouts++
			if ctx.Err() != nil {
				return nil, fmt.Errorf("IPbus exchange: %w", ctx.Err())
			}
			return nil, ErrTimeout
		}
		if err != nil {
			return nil, fmt.Errorf("receive: %w", err)
		}
		words, err := toWords(buf[:n])
		if err != nil || !accept(words) {
			c.stats.StaleReplies++
			continue
		}
		return words, nil
	}
}

func isReplyTo(id uint16) func([]uint32) bool {
	return func(w []uint32) bool {
		h, err := DecodePacketHeader(w[0])
		return err == nil && h.Type == Control && h.ID == id
	}
}

// send executes one control packet exactly once and returns the reply words.
func (c *Client) send(ctx context.Context, body []uint32) ([]uint32, error) {
	if c.opts.Untracked {
		// Every untracked reply carries packet ID 0, so a late reply to an
		// earlier request is told apart by its first transaction's ID.
		req := append([]uint32{PacketHeader{ID: 0, Type: Control}.Encode()}, body...)
		accept := func(w []uint32) bool {
			return isReplyTo(0)(w) && len(w) > 1 && len(body) > 0 && sameTransaction(w[1], body[0])
		}
		words, err := c.exchange(ctx, req, accept)
		for attempt := 0; errors.Is(err, ErrTimeout) && attempt < c.opts.Retries; attempt++ {
			c.stats.Retransmissions++
			words, err = c.exchange(ctx, req, accept)
		}
		return words, err
	}
	id := c.nextID
	if id == 0 { // 0 means "not tracked"; the target counts 1..0xffff
		id = 1
	}
	req := append([]uint32{PacketHeader{ID: id, Type: Control}.Encode()}, body...)
	words, err := c.exchange(ctx, req, isReplyTo(id))
	for attempt := 0; errors.Is(err, ErrTimeout) && attempt < c.opts.Retries; attempt++ {
		status, serr := c.status(ctx)
		if serr != nil {
			return nil, serr
		}
		switch status.NextExpectedID {
		case id: // the request never arrived
			c.stats.Retransmissions++
			words, err = c.exchange(ctx, req, isReplyTo(id))
		case following(id): // the reply was lost
			c.stats.ResendRequests++
			words, err = c.exchange(ctx, []uint32{PacketHeader{ID: id, Type: Resend}.Encode()}, isReplyTo(id))
		default:
			c.nextID = status.NextExpectedID
			return nil, fmt.Errorf("%w: target expects packet %d, sent %d", ErrMalformed, status.NextExpectedID, id)
		}
	}
	if err != nil {
		return nil, err
	}
	c.nextID = following(id)
	return words, nil
}

// sameTransaction reports whether a reply's transaction header answers the
// request's: the same transaction ID and type.
func sameTransaction(reply, request uint32) bool {
	r, err1 := DecodeTransactionHeader(reply)
	q, err2 := DecodeTransactionHeader(request)
	return err1 == nil && err2 == nil && r.ID == q.ID && r.Type == q.Type
}

func following(id uint16) uint16 {
	if id == 0xFFFF {
		return 1
	}
	return id + 1
}

// header numbers the next transaction; callers check 1 <= words <= 255.
func (c *Client) header(words int, t TransactionType) TransactionHeader {
	c.txID = (c.txID + 1) & 0xFFF
	return TransactionHeader{ID: c.txID, Words: uint8(words & 0xFF), Type: t, Info: Request} //nolint:gosec // checked by callers
}

// reply checks the transaction reply at w[0] and returns its data words.
func reply(w []uint32, want TransactionHeader, address uint32, data int) ([]uint32, error) {
	if len(w) < 1 {
		return nil, fmt.Errorf("%w: reply too short", ErrMalformed)
	}
	h, err := DecodeTransactionHeader(w[0])
	if err != nil {
		return nil, err
	}
	if h.ID != want.ID || h.Type != want.Type {
		return nil, fmt.Errorf("%w: reply %+v to request %+v", ErrMalformed, h, want)
	}
	if h.Info != Success {
		return nil, &BusError{Info: h.Info, Address: address, Done: int(h.Words)}
	}
	if len(w) < 1+data {
		return nil, fmt.Errorf("%w: reply has %d of %d data words", ErrMalformed, len(w)-1, data)
	}
	return w[1 : 1+data], nil
}

// MaxWordsPerTransaction is the protocol's limit (an 8-bit word count).
const MaxWordsPerTransaction = 255

// Read reads n consecutive registers starting at address.
func (c *Client) Read(ctx context.Context, address uint32, n int) ([]uint32, error) {
	if n < 1 || n > MaxWordsPerTransaction {
		return nil, fmt.Errorf("read of %d words: must be 1 to %d", n, MaxWordsPerTransaction)
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	h := c.header(n, Read)
	words, err := c.send(ctx, []uint32{h.Encode(), address})
	if err != nil {
		return nil, err
	}
	data, err := reply(words[1:], h, address, n)
	if err != nil {
		return nil, err
	}
	return append([]uint32(nil), data...), nil
}

// Write writes values to consecutive registers starting at address.
func (c *Client) Write(ctx context.Context, address uint32, values ...uint32) error {
	if len(values) < 1 || len(values) > MaxWordsPerTransaction {
		return fmt.Errorf("write of %d words: must be 1 to %d", len(values), MaxWordsPerTransaction)
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	h := c.header(len(values), Write)
	words, err := c.send(ctx, append([]uint32{h.Encode(), address}, values...))
	if err != nil {
		return err
	}
	_, err = reply(words[1:], h, address, 0)
	return err
}

// RMWSum adds addend to a register and returns its value before the change.
func (c *Client) RMWSum(ctx context.Context, address, addend uint32) (uint32, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	h := c.header(1, RMWSum)
	words, err := c.send(ctx, []uint32{h.Encode(), address, addend})
	if err != nil {
		return 0, err
	}
	data, err := reply(words[1:], h, address, 1)
	if err != nil {
		return 0, err
	}
	return data[0], nil
}
