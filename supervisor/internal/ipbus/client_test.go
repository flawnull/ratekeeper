package ipbus

import (
	"context"
	"encoding/binary"
	"errors"
	"net"
	"sync"
	"testing"
	"time"
)

// fakeTarget is a minimal IPbus 2.0 target with a register file, the
// reliability mechanism, and switches that lose the next request or reply.
type fakeTarget struct {
	t    *testing.T
	conn *net.UDPConn

	mu          sync.Mutex
	regs        map[uint32]uint32
	nextID      uint16
	cache       map[uint16][]byte
	dropRequest int           // drop this many incoming control packets
	dropReply   int           // execute, but do not send, this many replies
	delayNext   time.Duration // send the next reply this late
	executed    int
}

func newFakeTarget(t *testing.T) *fakeTarget {
	t.Helper()
	conn, err := net.ListenUDP("udp", &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1)})
	if err != nil {
		t.Fatal(err)
	}
	f := &fakeTarget{t: t, conn: conn, regs: map[uint32]uint32{}, nextID: 1, cache: map[uint16][]byte{}}
	go f.serve()
	t.Cleanup(func() { _ = conn.Close() })
	return f
}

func (f *fakeTarget) addr() string { return f.conn.LocalAddr().String() }

func (f *fakeTarget) reg(a uint32) uint32 {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.regs[a]
}

func (f *fakeTarget) executions() int {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.executed
}

func (f *fakeTarget) serve() {
	buf := make([]byte, 9000)
	for {
		n, peer, err := f.conn.ReadFromUDP(buf)
		if err != nil {
			return
		}
		out := f.handle(buf[:n])
		if out == nil {
			continue
		}
		f.mu.Lock()
		delay := f.delayNext
		f.delayNext = 0
		f.mu.Unlock()
		if delay > 0 {
			go func() {
				time.Sleep(delay)
				_, _ = f.conn.WriteToUDP(out, peer)
			}()
			continue
		}
		_, _ = f.conn.WriteToUDP(out, peer)
	}
}

func (f *fakeTarget) handle(b []byte) []byte {
	f.mu.Lock()
	defer f.mu.Unlock()
	w := make([]uint32, len(b)/4)
	for i := range w {
		w[i] = binary.BigEndian.Uint32(b[4*i:])
	}
	h, err := DecodePacketHeader(w[0])
	if err != nil {
		return nil
	}
	switch h.Type {
	case Status:
		out := make([]uint32, 16)
		out[0] = PacketHeader{Type: Status}.Encode()
		out[1], out[2] = 1500, 16
		out[3] = PacketHeader{ID: f.nextID, Type: Control}.Encode()
		return toBytes(out)
	case Resend:
		return f.cache[h.ID]
	case Control:
	}
	tracked := h.ID != 0 // packet ID 0 is executed without tracking
	if tracked && h.ID != f.nextID {
		return nil
	}
	if f.dropRequest > 0 {
		f.dropRequest--
		return nil
	}
	out := []uint32{w[0]}
	for i := 1; i < len(w); {
		th, _ := DecodeTransactionHeader(w[i])
		addr := w[i+1]
		switch th.Type {
		case Read:
			if addr >= 0x100 {
				out = append(out, TransactionHeader{ID: th.ID, Type: Read, Info: ReadError}.Encode())
				i = len(w)
				continue
			}
			out = append(out, TransactionHeader{ID: th.ID, Words: th.Words, Type: Read, Info: Success}.Encode())
			for k := range uint32(th.Words) {
				out = append(out, f.regs[addr+k])
			}
			i += 2
		case Write:
			for k := range uint32(th.Words) {
				f.regs[addr+k] = w[i+2+int(k)]
			}
			out = append(out, TransactionHeader{ID: th.ID, Words: th.Words, Type: Write, Info: Success}.Encode())
			i += 2 + int(th.Words)
		case RMWSum:
			old := f.regs[addr]
			f.regs[addr] = old + w[i+2]
			out = append(out, TransactionHeader{ID: th.ID, Words: 1, Type: RMWSum, Info: Success}.Encode(), old)
			i += 3
		case ReadNonIncrementing, WriteNonIncrementing, RMWBits:
			i = len(w) // not used by these tests
		}
	}
	f.executed++
	reply := toBytes(out)
	if tracked {
		f.cache[h.ID] = reply
		f.nextID = following(f.nextID)
	}
	if f.dropReply > 0 {
		f.dropReply--
		return nil
	}
	return reply
}

func dial(t *testing.T, f *fakeTarget) *Client {
	t.Helper()
	c, err := Dial(context.Background(), f.addr(), Options{Timeout: 50 * time.Millisecond, Retries: 3})
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = c.Close() })
	return c
}

func TestHeadersMatchTheSpecificationLayout(t *testing.T) {
	if got := (PacketHeader{ID: 0x1234, Type: Control}).Encode(); got != 0x201234F0 {
		t.Errorf("packet header %#08x", got)
	}
	if got := (TransactionHeader{ID: 0xABC, Words: 3, Type: Write, Info: Request}).Encode(); got != 0x2ABC031F {
		t.Errorf("transaction header %#08x", got)
	}
}

func TestHeadersRoundTrip(t *testing.T) {
	for id := 0; id <= 0xFFFF; id += 251 {
		for _, typ := range []PacketType{Control, Status, Resend} {
			h := PacketHeader{ID: uint16(id), Type: typ}
			if got, err := DecodePacketHeader(h.Encode()); err != nil || got != h {
				t.Errorf("%+v: got %+v, %v", h, got, err)
			}
		}
	}
}

func TestReadWriteAndRMW(t *testing.T) {
	f := newFakeTarget(t)
	c := dial(t, f)
	ctx := context.Background()
	if err := c.Write(ctx, 0x10, 7, 8, 9); err != nil {
		t.Fatal(err)
	}
	got, err := c.Read(ctx, 0x10, 3)
	if err != nil || len(got) != 3 || got[0] != 7 || got[2] != 9 {
		t.Fatalf("read %v, %v", got, err)
	}
	old, err := c.RMWSum(ctx, 0x10, 5)
	if err != nil || old != 7 || f.reg(0x10) != 12 {
		t.Fatalf("rmw old %d, now %d, %v", old, f.reg(0x10), err)
	}
}

func TestBusErrorsAreReported(t *testing.T) {
	f := newFakeTarget(t)
	c := dial(t, f)
	_, err := c.Read(context.Background(), 0x200, 1)
	var be *BusError
	if !errors.As(err, &be) || be.Info != ReadError {
		t.Fatalf("got %v, want a read bus error", err)
	}
}

func TestALostRequestIsSentAgainAndRunsOnce(t *testing.T) {
	f := newFakeTarget(t)
	c := dial(t, f)
	f.mu.Lock()
	f.dropRequest = 1
	f.mu.Unlock()
	if _, err := c.RMWSum(context.Background(), 0x20, 1); err != nil {
		t.Fatal(err)
	}
	if f.reg(0x20) != 1 || c.Stats().Retransmissions != 1 {
		t.Fatalf("counter %d, retransmissions %d", f.reg(0x20), c.Stats().Retransmissions)
	}
}

func TestALostReplyIsResentAndTheWriteRunsOnce(t *testing.T) {
	f := newFakeTarget(t)
	c := dial(t, f)
	f.mu.Lock()
	f.dropReply = 1
	f.mu.Unlock()
	old, err := c.RMWSum(context.Background(), 0x20, 1)
	if err != nil {
		t.Fatal(err)
	}
	if old != 0 || f.reg(0x20) != 1 || f.executions() != 1 || c.Stats().ResendRequests != 1 {
		t.Fatalf("old %d, counter %d, executed %d, resends %d", old, f.reg(0x20), f.executions(), c.Stats().ResendRequests)
	}
	// The next packet continues the sequence.
	if err := c.Write(context.Background(), 0x21, 4); err != nil {
		t.Fatal(err)
	}
}

func TestATargetThatNeverAnswersTimesOut(t *testing.T) {
	f := newFakeTarget(t)
	c := dial(t, f)
	_ = f.conn.Close()
	_, err := c.Read(context.Background(), 0, 1)
	if !errors.Is(err, ErrTimeout) {
		t.Fatalf("got %v, want ErrTimeout", err)
	}
}

func FuzzToWords(f *testing.F) {
	f.Add(toBytes([]uint32{PacketHeader{ID: 3}.Encode(), 1, 2}))
	f.Add([]byte{0xf0, 0x00, 0x00, 0x20})
	f.Fuzz(func(t *testing.T, b []byte) {
		words, err := toWords(b)
		if err != nil {
			return
		}
		if len(words) != len(b)/4 {
			t.Fatalf("%d words from %d bytes", len(words), len(b))
		}
		if _, err := DecodePacketHeader(words[0]); err != nil {
			t.Fatalf("accepted a packet with a bad header: %v", err)
		}
		for _, w := range words[1:] {
			_, _ = DecodeTransactionHeader(w)
		}
	})
}

func TestAnUntrackedClientSkipsALateReplyToAnEarlierRead(t *testing.T) {
	f := newFakeTarget(t)
	f.mu.Lock()
	f.regs[1], f.regs[2] = 11, 22
	f.delayNext = 120 * time.Millisecond // the first reply arrives after a retry has been answered
	f.mu.Unlock()
	c, err := Dial(context.Background(), f.addr(), Options{Timeout: 50 * time.Millisecond, Retries: 3, Untracked: true})
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = c.Close() })
	v, err := c.Read(context.Background(), 1, 1)
	if err != nil || v[0] != 11 {
		t.Fatalf("first read: %v, %v", v, err)
	}
	time.Sleep(150 * time.Millisecond) // the late reply is now waiting in the socket
	v, err = c.Read(context.Background(), 2, 1)
	if err != nil || v[0] != 22 {
		t.Fatalf("second read took the late reply: %v, %v", v, err)
	}
	if c.Stats().StaleReplies == 0 {
		t.Error("the late reply was not counted as stale")
	}
}
