package provenance

import (
	"bytes"
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"errors"
	"math"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// The golden files are read with encoding/json, not with ParseJSON, so a bug
// in the parser under test cannot also change the expected values.
func loadCases[T any](t testing.TB, name string) []T {
	t.Helper()
	raw, err := os.ReadFile(filepath.Join("..", "..", "..", "tests", "golden", "provenance", name))
	if err != nil {
		t.Fatalf("read golden file: %v", err)
	}
	var file struct {
		Cases []T `json:"cases"`
	}
	if err := json.Unmarshal(raw, &file); err != nil {
		t.Fatalf("parse %s: %v", name, err)
	}
	if len(file.Cases) == 0 {
		t.Fatalf("%s has no cases", name)
	}
	return file.Cases
}

type textCase struct {
	Name      string `json:"name"`
	InputJSON string `json:"input_json"`
	Canonical string `json:"canonical"`
	SHA256    string `json:"sha256"`
}

func TestRFC8785AppendixBNumbers(t *testing.T) {
	for _, c := range loadCases[struct {
		IEEEHex   string `json:"ieee_hex"`
		Canonical string `json:"canonical"`
	}](t, "numbers.json") {
		bits, err := hex.DecodeString(c.IEEEHex)
		if err != nil || len(bits) != 8 {
			t.Fatalf("bad ieee_hex %q", c.IEEEHex)
		}
		x := math.Float64frombits(binary.BigEndian.Uint64(bits))
		got, err := Canonicalize(x)
		if err != nil {
			t.Errorf("%s: %v", c.IEEEHex, err)
			continue
		}
		if string(got) != c.Canonical {
			t.Errorf("%s: got %s, golden %s", c.IEEEHex, got, c.Canonical)
		}
	}
}

func TestGoldenCanonicalForm(t *testing.T) {
	for _, c := range loadCases[textCase](t, "canonical.json") {
		t.Run(c.Name, func(t *testing.T) {
			got, err := CanonicalizeJSONText([]byte(c.InputJSON))
			if err != nil {
				t.Fatal(err)
			}
			if string(got) != c.Canonical {
				t.Errorf("got %s\ngolden %s", got, c.Canonical)
			}
			sum := sha256.Sum256(got)
			if hex.EncodeToString(sum[:]) != c.SHA256 {
				t.Errorf("sha256 %x, golden %s", sum, c.SHA256)
			}
		})
	}
}

func TestGoldenInvalidInputsAreRejected(t *testing.T) {
	for _, c := range loadCases[textCase](t, "invalid.json") {
		t.Run(c.Name, func(t *testing.T) {
			got, err := CanonicalizeJSONText([]byte(c.InputJSON))
			if !errors.Is(err, ErrNotIJSON) {
				t.Errorf("got %q, %v; want ErrNotIJSON", got, err)
			}
		})
	}
}

func TestGoldenDatasetFileHashes(t *testing.T) {
	type description struct {
		Kind      string `json:"kind"`
		DOI       string `json:"doi"`
		File      string `json:"file"`
		SizeBytes int64  `json:"size_bytes"`
		SHA256    string `json:"sha256"`
	}
	for _, c := range loadCases[struct {
		Description description `json:"description"`
		Canonical   string      `json:"canonical"`
		ContentHash string      `json:"content_hash"`
	}](t, "dataset_files.json") {
		d := c.Description
		t.Run(d.File, func(t *testing.T) {
			if d.Kind != "dataset_file" {
				t.Fatalf("kind %q", d.Kind)
			}
			rebuilt := DatasetFileDescription(d.DOI, d.File, d.SizeBytes, d.SHA256)
			got, err := Canonicalize(rebuilt)
			if err != nil {
				t.Fatal(err)
			}
			if string(got) != c.Canonical {
				t.Errorf("got %s\ngolden %s", got, c.Canonical)
			}
			h, err := ContentHash(rebuilt)
			if err != nil {
				t.Fatal(err)
			}
			if h != c.ContentHash {
				t.Errorf("content hash %s, golden %s", h, c.ContentHash)
			}
		})
	}
}

func TestParsedTextMatchesDirectValues(t *testing.T) {
	// Values built in Go and the same values read from JSON text hash alike.
	direct := map[string]any{"b": []any{int64(1), 2.5, "x", nil, true}, "a": map[string]any{}}
	parsed, err := ParseJSON([]byte(` { "a" : { } , "b" : [ 1 , 2.5e0 , "x" , null , true ] } `))
	if err != nil {
		t.Fatal(err)
	}
	h1, err1 := ContentHash(direct)
	h2, err2 := ContentHash(parsed)
	if err1 != nil || err2 != nil || h1 != h2 {
		t.Errorf("direct %s (%v), parsed %s (%v)", h1, err1, h2, err2)
	}
}

func TestIntegersBeyond2To53AreRejectedNotRounded(t *testing.T) {
	for _, v := range []any{int64(1 << 53), int64(-(1 << 53)), uint64(1 << 53), uint64(math.MaxUint64)} {
		if _, err := Canonicalize(v); !errors.Is(err, ErrNotIJSON) {
			t.Errorf("%v: got %v, want ErrNotIJSON", v, err)
		}
	}
	got, err := Canonicalize(int64(1<<53 - 1))
	if err != nil || string(got) != "9007199254740991" {
		t.Errorf("2^53-1: got %s, %v", got, err)
	}
}

func TestRejectsNonJSONValues(t *testing.T) {
	cyclic := map[string]any{}
	cyclic["self"] = cyclic
	cases := map[string]any{
		"nan":          math.NaN(),
		"inf":          math.Inf(1),
		"-inf":         math.Inf(-1),
		"float32":      float32(1.5),
		"int_key":      map[int]any{1: "x"},
		"typed_slice":  []string{"a"},
		"invalid_utf8": "\xff",
		"surrogate":    "\xed\xa0\x80", // U+D800 encoded as if it were a scalar value
		"bad_key":      map[string]any{"\xff": 1},
		"cyclic":       cyclic,
	}
	for name, v := range cases {
		if _, err := Canonicalize(v); !errors.Is(err, ErrNotIJSON) {
			t.Errorf("%s: got %v, want ErrNotIJSON", name, err)
		}
	}
}

func TestSyntaxErrors(t *testing.T) {
	for _, text := range []string{
		"", " ", "[NaN]", "Infinity", "[1,]", "{\"a\":1,}", "01", "1.", ".5", "-", "1e", "+1",
		"\"\x01\"", "\"\\x\"", "\"\\u12\"", "{\"a\" 1}", "{1:2}", "tru", "[1 2]", "1 2", "\"abc",
		"\xff",
	} {
		if v, err := ParseJSON([]byte(text)); !errors.Is(err, ErrSyntax) {
			t.Errorf("%q: got %v, %v; want ErrSyntax", text, v, err)
		}
	}
}

func TestParseEdgeCases(t *testing.T) {
	cases := []struct{ in, want string }{
		{"1e-400", "0"},                      // underflow reads as zero, as in Python
		{"-0.0", "0"},                        // RFC 8785 writes -0 as 0
		{`{"a":1,"a":2}`, `{"a":2}`},         // last duplicate wins, as in Python's json
		{`"\/"`, `"/"`},                      // the solidus escape is not kept
		{`"\ud83d\ude00"`, "\"\U0001F600\""}, // surrogate pair to one code point
	}
	for _, c := range cases {
		got, err := CanonicalizeJSONText([]byte(c.in))
		if err != nil || string(got) != c.want {
			t.Errorf("%s: got %s, %v; want %s", c.in, got, err, c.want)
		}
	}
}

func TestNestingLimit(t *testing.T) {
	deep := strings.Repeat("[", maxDepth+2) + strings.Repeat("]", maxDepth+2)
	if _, err := ParseJSON([]byte(deep)); !errors.Is(err, ErrNotIJSON) {
		t.Errorf("got %v, want ErrNotIJSON", err)
	}
	ok := strings.Repeat("[", maxDepth) + strings.Repeat("]", maxDepth)
	if _, err := CanonicalizeJSONText([]byte(ok)); err != nil {
		t.Errorf("%d levels: %v", maxDepth, err)
	}
}

func TestContentHashFormat(t *testing.T) {
	h, err := ContentHash(map[string]any{"kind": "test"})
	if err != nil {
		t.Fatal(err)
	}
	if !strings.HasPrefix(h, HashPrefix) || len(h) != len(HashPrefix)+64 {
		t.Errorf("content hash %q", h)
	}
}

func TestKindSeparatesArtifactTypes(t *testing.T) {
	d := DatasetFileDescription("10.5281/zenodo.1", "f.h5", 1, strings.Repeat("0", 64))
	h1, _ := ContentHash(d)
	d["kind"] = "model"
	h2, _ := ContentHash(d)
	if h1 == h2 {
		t.Error("changing kind did not change the hash")
	}
}

// FuzzCanonicalFormIsFixedPoint checks that anything ParseJSON accepts has a
// canonical form, and that canonicalizing the canonical form changes nothing.
func FuzzCanonicalFormIsFixedPoint(f *testing.F) {
	for _, c := range loadCases[textCase](f, "canonical.json") {
		f.Add([]byte(c.InputJSON))
	}
	for _, c := range loadCases[textCase](f, "invalid.json") {
		f.Add([]byte(c.InputJSON))
	}
	f.Fuzz(func(t *testing.T, text []byte) {
		v, err := ParseJSON(text)
		if err != nil {
			if !errors.Is(err, ErrSyntax) && !errors.Is(err, ErrNotIJSON) {
				t.Fatalf("unclassified error %v", err)
			}
			return
		}
		once, err := Canonicalize(v)
		if err != nil {
			t.Fatalf("parsed value has no canonical form: %v", err)
		}
		twice, err := CanonicalizeJSONText(once)
		if err != nil {
			t.Fatalf("canonical form %q does not parse: %v", once, err)
		}
		if !bytes.Equal(once, twice) {
			t.Fatalf("not a fixed point:\n%q\n%q", once, twice)
		}
	})
}
