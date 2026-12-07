// Package provenance computes content hashes for artifacts: datasets, models,
// RTL builds and menus.
//
// A content hash is "sha256:" + the SHA-256 of the RFC 8785 (JCS) canonical
// JSON of a description of the artifact. The same rule lives in Python
// (ml/src/ratekeeper/provenance) and C++ (l1emu/src/provenance). All three are
// tested against tests/golden/provenance/.
//
// This file is our own implementation of https://www.rfc-editor.org/rfc/rfc8785:
//
//   - Objects: members sorted by key, comparing keys as UTF-16 code units
//     (section 3.2.3). No whitespace anywhere.
//   - Strings: escaped as ECMAScript JSON.stringify does: \" \\ \b \f \n \r \t,
//     other controls below U+0020 as \u00xx in lowercase hex; everything else
//     is written as UTF-8 (section 3.2.2.2).
//   - Numbers: IEEE 754 doubles written with the ECMAScript Number-to-String
//     algorithm (ECMA-262 Number::toString; RFC 8785 section 3.2.2.3).
//   - Input must be I-JSON (RFC 7493): no lone surrogates, no NaN or infinity.
//
// encoding/json is not used to read JSON text: it replaces lone surrogates
// with U+FFFD instead of rejecting them, and reads integers into float64 only
// when asked. ParseJSON reads every number as a double, as RFC 8785 requires,
// so 9007199254740993 reads as 9007199254740992.
package provenance

import (
	"bytes"
	"errors"
	"fmt"
	"math"
	"slices"
	"strconv"
	"strings"
	"unicode/utf16"
	"unicode/utf8"
)

// ErrNotIJSON reports a value that is not I-JSON (RFC 7493) and so has no
// canonical form.
var ErrNotIJSON = errors.New("not I-JSON")

// ErrSyntax reports JSON text that does not follow RFC 8259.
var ErrSyntax = errors.New("invalid JSON")

const (
	// maxSafeInteger is the largest integer magnitude a double holds exactly,
	// so every JSON parser reads the same value back (RFC 7493, section 2.2).
	maxSafeInteger = 1<<53 - 1

	// ECMA-262 Number::toString writes plain decimals while the decimal
	// exponent n (value = 0.digits * 10^n) satisfies
	// minPlainExponent < n <= maxPlainExponent.
	maxPlainExponent = 21
	minPlainExponent = -6

	// maxDepth bounds nesting so hostile input cannot exhaust the stack, and
	// so a Go map that contains itself fails instead of recursing forever.
	// Python's json module stops near 1000 levels.
	maxDepth = 512
)

// Canonicalize returns the RFC 8785 canonical UTF-8 encoding of a JSON value.
//
// Accepted Go types: nil, bool, float64, the built-in integer types, string,
// []any and map[string]any. Integers beyond 2^53 - 1 in magnitude are
// rejected rather than rounded. Other types, float32 included, must be
// converted by the caller.
func Canonicalize(v any) ([]byte, error) {
	var b bytes.Buffer
	if err := writeValue(&b, v, 0); err != nil {
		return nil, err
	}
	return b.Bytes(), nil
}

// CanonicalizeJSONText canonicalizes JSON text. This is the form the golden
// vectors test in every language.
func CanonicalizeJSONText(text []byte) ([]byte, error) {
	v, err := ParseJSON(text)
	if err != nil {
		return nil, err
	}
	return Canonicalize(v)
}

func writeValue(b *bytes.Buffer, v any, depth int) error {
	if depth > maxDepth {
		return fmt.Errorf("%w: nested deeper than %d levels", ErrNotIJSON, maxDepth)
	}
	switch x := v.(type) {
	case nil:
		b.WriteString("null")
	case bool:
		b.WriteString(strconv.FormatBool(x))
	case float64:
		s, err := formatNumber(x)
		if err != nil {
			return err
		}
		b.WriteString(s)
	case int:
		return writeInt(b, int64(x))
	case int8:
		return writeInt(b, int64(x))
	case int16:
		return writeInt(b, int64(x))
	case int32:
		return writeInt(b, int64(x))
	case int64:
		return writeInt(b, x)
	case uint:
		return writeUint(b, uint64(x))
	case uint8:
		return writeUint(b, uint64(x))
	case uint16:
		return writeUint(b, uint64(x))
	case uint32:
		return writeUint(b, uint64(x))
	case uint64:
		return writeUint(b, x)
	case string:
		return writeString(b, x)
	case []any:
		return writeArray(b, x, depth)
	case map[string]any:
		return writeObject(b, x, depth)
	default:
		return fmt.Errorf("%w: %T is not a JSON type", ErrNotIJSON, v)
	}
	return nil
}

func writeInt(b *bytes.Buffer, x int64) error {
	if x > maxSafeInteger || x < -maxSafeInteger {
		return fmt.Errorf("%w: integer %d is not exactly representable as a double", ErrNotIJSON, x)
	}
	b.WriteString(strconv.FormatInt(x, 10))
	return nil
}

func writeUint(b *bytes.Buffer, x uint64) error {
	if x > maxSafeInteger {
		return fmt.Errorf("%w: integer %d is not exactly representable as a double", ErrNotIJSON, x)
	}
	b.WriteString(strconv.FormatUint(x, 10))
	return nil
}

// formatNumber is ECMAScript Number::toString for a finite double.
func formatNumber(x float64) (string, error) {
	if math.IsNaN(x) || math.IsInf(x, 0) {
		return "", fmt.Errorf("%w: %v is not a JSON number", ErrNotIJSON, x)
	}
	if x == 0 {
		return "0", nil // also for -0
	}
	sign := ""
	if x < 0 {
		sign, x = "-", -x
	}
	// Precision -1 gives the shortest digit string that round-trips, which is
	// the "k as small as possible" rule of Number::toString. The form is
	// d.ddde±XX, so x = 0.digits * 10^(XX+1).
	mantissa, expText, _ := strings.Cut(strconv.FormatFloat(x, 'e', -1, 64), "e")
	exp, err := strconv.Atoi(expText)
	if err != nil {
		return "", fmt.Errorf("parse exponent of %q: %w", expText, err)
	}
	digits := strings.TrimRight(strings.Replace(mantissa, ".", "", 1), "0")
	k := len(digits)
	n := exp + 1
	switch {
	case k <= n && n <= maxPlainExponent:
		return sign + digits + strings.Repeat("0", n-k), nil
	case 0 < n && n <= maxPlainExponent:
		return sign + digits[:n] + "." + digits[n:], nil
	case minPlainExponent < n && n <= 0:
		return sign + "0." + strings.Repeat("0", -n) + digits, nil
	}
	e := n - 1
	m := digits
	if k > 1 {
		m = digits[:1] + "." + digits[1:]
	}
	expSign := "+"
	if e < 0 {
		expSign, e = "-", -e
	}
	return sign + m + "e" + expSign + strconv.Itoa(e), nil
}

func writeString(b *bytes.Buffer, s string) error {
	// Go's UTF-8 decoder treats encoded surrogates as invalid, so this also
	// rejects lone surrogates.
	if !utf8.ValidString(s) {
		return fmt.Errorf("%w: string %q is not valid UTF-8", ErrNotIJSON, s)
	}
	b.WriteByte('"')
	for i := range len(s) {
		c := s[i]
		switch c {
		case '"':
			b.WriteString(`\"`)
		case '\\':
			b.WriteString(`\\`)
		case '\b':
			b.WriteString(`\b`)
		case '\f':
			b.WriteString(`\f`)
		case '\n':
			b.WriteString(`\n`)
		case '\r':
			b.WriteString(`\r`)
		case '\t':
			b.WriteString(`\t`)
		default:
			if c < 0x20 {
				fmt.Fprintf(b, `\u%04x`, c)
			} else {
				b.WriteByte(c)
			}
		}
	}
	b.WriteByte('"')
	return nil
}

func writeArray(b *bytes.Buffer, items []any, depth int) error {
	b.WriteByte('[')
	for i, item := range items {
		if i > 0 {
			b.WriteByte(',')
		}
		if err := writeValue(b, item, depth+1); err != nil {
			return err
		}
	}
	b.WriteByte(']')
	return nil
}

type member struct {
	key   string
	utf16 []uint16
}

func writeObject(b *bytes.Buffer, members map[string]any, depth int) error {
	keys := make([]member, 0, len(members))
	for k := range members {
		keys = append(keys, member{k, utf16.Encode([]rune(k))})
	}
	slices.SortFunc(keys, func(x, y member) int { return slices.Compare(x.utf16, y.utf16) })
	b.WriteByte('{')
	for i, m := range keys {
		if i > 0 {
			b.WriteByte(',')
		}
		if err := writeString(b, m.key); err != nil {
			return err
		}
		b.WriteByte(':')
		if err := writeValue(b, members[m.key], depth+1); err != nil {
			return err
		}
	}
	b.WriteByte('}')
	return nil
}
