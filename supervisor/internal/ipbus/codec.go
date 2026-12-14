// Package ipbus is an IPbus 2.0 client over UDP.
//
// The protocol is CERN's IPbus 2.0 ("IPbus Protocol Version 2.0",
// ipbus.web.cern.ch; C. Ghabrous Larrea et al., JINST 10 (2015) C02019). The
// emulator's target is l1emu/src/ipbus; both sides are tested against the
// same header layouts below.
//
// Packet header:      [31:28] version 2, [27:24] reserved 0, [23:8] packet ID,
//
//	[7:4] byte-order qualifier 0xf, [3:0] packet type.
//
// Transaction header: [31:28] version 2, [27:16] transaction ID, [15:8] words,
//
//	[7:4] type ID, [3:0] info code.
//
// The client sends big-endian words, as uHAL does.
package ipbus

import (
	"encoding/binary"
	"errors"
	"fmt"
)

const (
	protocolVersion    = 2
	byteOrderQualifier = 0xF
)

// PacketType is the low nibble of a packet header.
type PacketType uint8

// Packet types.
const (
	Control PacketType = 0x0
	Status  PacketType = 0x1
	Resend  PacketType = 0x2
)

// TransactionType is the type ID of a transaction header.
type TransactionType uint8

// Transaction types.
const (
	Read                 TransactionType = 0x0
	Write                TransactionType = 0x1
	ReadNonIncrementing  TransactionType = 0x2
	WriteNonIncrementing TransactionType = 0x3
	RMWBits              TransactionType = 0x4
	RMWSum               TransactionType = 0x5
)

// InfoCode is the low nibble of a transaction header.
type InfoCode uint8

// Info codes.
const (
	Success      InfoCode = 0x0
	BadHeader    InfoCode = 0x1
	ReadError    InfoCode = 0x4
	WriteError   InfoCode = 0x5
	ReadTimeout  InfoCode = 0x6
	WriteTimeout InfoCode = 0x7
	Request      InfoCode = 0xF
)

func (c InfoCode) String() string {
	switch c {
	case Success:
		return "success"
	case BadHeader:
		return "bad header"
	case ReadError:
		return "bus error on read"
	case WriteError:
		return "bus error on write"
	case ReadTimeout:
		return "bus timeout on read"
	case WriteTimeout:
		return "bus timeout on write"
	case Request:
		return "request"
	default:
		return fmt.Sprintf("info code %#x", uint8(c))
	}
}

// PacketHeader is the first word of every packet.
type PacketHeader struct {
	ID   uint16
	Type PacketType
}

// Encode returns the header word.
func (h PacketHeader) Encode() uint32 {
	return protocolVersion<<28 | uint32(h.ID)<<8 | byteOrderQualifier<<4 | uint32(h.Type)
}

// ErrMalformed reports a reply that does not follow the protocol.
var ErrMalformed = errors.New("malformed IPbus packet")

// DecodePacketHeader parses a packet header word.
func DecodePacketHeader(w uint32) (PacketHeader, error) {
	t := w & 0xF
	if w>>28 != protocolVersion || (w>>24)&0xF != 0 || (w>>4)&0xF != byteOrderQualifier || t > 2 {
		return PacketHeader{}, fmt.Errorf("%w: packet header %#08x", ErrMalformed, w)
	}
	return PacketHeader{ID: uint16(w >> 8 & 0xFFFF), Type: PacketType(t)}, nil //nolint:gosec // 16-bit field
}

// TransactionHeader starts every transaction.
type TransactionHeader struct {
	ID    uint16 // 12 bits
	Words uint8
	Type  TransactionType
	Info  InfoCode
}

// Encode returns the header word.
func (h TransactionHeader) Encode() uint32 {
	return protocolVersion<<28 | uint32(h.ID&0xFFF)<<16 | uint32(h.Words)<<8 |
		uint32(h.Type)<<4 | uint32(h.Info)
}

// DecodeTransactionHeader parses a transaction header word.
func DecodeTransactionHeader(w uint32) (TransactionHeader, error) {
	if w>>28 != protocolVersion || (w>>4)&0xF > uint32(RMWSum)+2 {
		return TransactionHeader{}, fmt.Errorf("%w: transaction header %#08x", ErrMalformed, w)
	}
	return TransactionHeader{
		ID:    uint16(w >> 16 & 0xFFF), //nolint:gosec // 12-bit field
		Words: uint8(w >> 8 & 0xFF),    //nolint:gosec // 8-bit field
		Type:  TransactionType((w >> 4) & 0xF),
		Info:  InfoCode(w & 0xF),
	}, nil
}

func toBytes(words []uint32) []byte {
	b := make([]byte, 4*len(words))
	for i, w := range words {
		binary.BigEndian.PutUint32(b[4*i:], w)
	}
	return b
}

// toWords reads a reply in either byte order, as the target may answer in
// the order it was asked in; this client always asks big-endian.
func toWords(b []byte) ([]uint32, error) {
	if len(b) == 0 || len(b)%4 != 0 {
		return nil, fmt.Errorf("%w: %d bytes", ErrMalformed, len(b))
	}
	order := binary.ByteOrder(binary.BigEndian)
	if _, err := DecodePacketHeader(order.Uint32(b)); err != nil {
		order = binary.LittleEndian
		if _, err := DecodePacketHeader(order.Uint32(b)); err != nil {
			return nil, err
		}
	}
	words := make([]uint32, len(b)/4)
	for i := range words {
		words[i] = order.Uint32(b[4*i:])
	}
	return words, nil
}
