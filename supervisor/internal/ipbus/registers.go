package ipbus

// The trigger's register map (word addresses). tests/golden/registers.json is
// the reference; registers_test.go checks these values against it.
const (
	RegMagic           uint32 = 0x00 // RO, "RKTR"
	RegVersion         uint32 = 0x01 // RO
	RegCtrl            uint32 = 0x02 // RW, bit 0: enable
	RegThresholdNext   uint32 = 0x03 // RW, active from the next lumisection
	RegThresholdActive uint32 = 0x04 // RO
	RegLSSeq           uint32 = 0x05 // RO, lumisection boundaries since reset
	RegLSEvents        uint32 = 0x06 // RO, events in the last closed lumisection
	RegLSAccepts       uint32 = 0x07 // RO, accepts in it
	RegLSThreshold     uint32 = 0x08 // RO, threshold in force during it
	RegLiveEvents      uint32 = 0x09 // RO
	RegLiveAccepts     uint32 = 0x0A // RO
	RegLatency         uint32 = 0x0B // RO, scorer latency in clock cycles
	RegLSNumber        uint32 = 0x0C // RO, CMS number of the last closed lumisection
	RegLiveLSNumber    uint32 = 0x0D // RO, CMS number of the lumisection in progress

	// MagicValue identifies the trigger: "RKTR".
	MagicValue uint32 = 0x524B5452
	// VersionValue is the register map version.
	VersionValue uint32 = 0x00010000
)
