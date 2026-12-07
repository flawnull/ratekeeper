package provenance

import (
	"crypto/sha256"
	"encoding/hex"
)

// HashPrefix names the hash function in every content hash.
const HashPrefix = "sha256:"

// ContentHash hashes a JSON description of an artifact: HashPrefix followed
// by the lowercase hex SHA-256 of its canonical form.
func ContentHash(description any) (string, error) {
	canonical, err := Canonicalize(description)
	if err != nil {
		return "", err
	}
	sum := sha256.Sum256(canonical)
	return HashPrefix + hex.EncodeToString(sum[:]), nil
}

// DatasetFileDescription describes one dataset file by what it contains, not
// where or when it was fetched. "kind" keeps descriptions of different
// artifact types from colliding.
func DatasetFileDescription(doi, file string, sizeBytes int64, sha256Hex string) map[string]any {
	return map[string]any{
		"kind":       "dataset_file",
		"doi":        doi,
		"file":       file,
		"size_bytes": sizeBytes,
		"sha256":     sha256Hex,
	}
}
