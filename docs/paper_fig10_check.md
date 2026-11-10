# Checking the SimAI paper's Section 5.1 numbers (Figure 10)

Source: `docs/simai_paper.pdf` (NSDI'25 SimAI), Section 5.1 text on page 550 (USENIX page numbering), Figure 10 on the same page (PDF page 11).
Prepared by: Xiaoyu (B). Status: reading check only; no change to any existing file.

## 1. Numbers stated in the paper text (quoted)

- H100, GPT-3 175B, 1,024 GPUs: "Upgrading from 200Gbps to 400Gbps results in a 19% performance gain."
- H20, GPT-3 175B: "When network bandwidth is increased from 100Gbps to 200Gbps, end-to-end training performance improves by 11%. However, increasing from 200Gbps to 400Gbps yields only a 6% performance gain."
- The text gives no 100→200 figure for H100, and no global batch size anywhere in the paper.
- The model table (Section 5 table, GPT-3 175B row) lists TP 8, PP 8, FFN 49152, hidden 12288, 96 layers, sequence 2048. It is not stated that Figure 10 used exactly these parallel settings.

## 2. Values read from Figure 10 (raster reading, approx. ±0.05×10⁶ µs)

Figure 10 has two bars per bandwidth. The legend's "Groundtruth" hatch resembles the "SimAI-Model" hatch, so which bar is which is not fully certain. The right-hand bar in each group is used below because it matches the text numbers more closely.

| GPU | Bandwidth | Iteration time (read, s) | Gain to next bandwidth |
|---|---|---|---|
| H100 | 100G | ~2.35 | 100→200: ~38% (not in the text) |
| H100 | 200G | ~1.70 | 200→400: ~21% (text: 19%) |
| H100 | 400G | ~1.41 | |
| H20 | 100G | ~5.92 | 100→200: ~12% (text: 11%) |
| H20 | 200G | ~5.28 | 200→400: ~6.5% (text: 6%) |
| H20 | 400G | ~4.96 | |

Reading the left-hand bars gives H100 200→400 ~24% and H20 100→200 ~10%, 200→400 ~6%. These are within reading error of the text values.

## 3. Comparison with our E1 (run with the same flags as Tianyi's E1, GBS 1536, `-nic` = bw/8)

| Quantity | Paper figure (read) | Our E1 |
|---|---|---|
| H100 100→200 | ~38% | 8.0% |
| H100 200→400 | ~21% (text 19%) | 4.1% |
| H20 100→200 | ~12% (text 11%) | 1.4% |
| H20 200→400 | ~6.5% (text 6%) | 0.7% |
| H100 iteration time at 200G | ~1.7 s | 8.0 s |
| H20 iteration time at 200G | ~5.3 s | 46.8 s |

Observations:

- The trend agrees: the 100→200 gain is larger than the 200→400 gain, and H20 gains are smaller than H100 gains.
- The magnitude does not agree. Our gains are 3–10 times smaller, and our iteration times are 4–9 times larger.
- Rough consistency check (not a result): with the paper's absolute times and a compute-efficiency assumption of 0.5, the implied global batch is on the order of 200 sequences. Our E1 uses GBS 1536. This is an inference that depends on the efficiency assumption and on the unstated batch size. It is not a finding until checked.

## 4. Implications

- The text numbers (19%, 11%, 6%) can be quoted with the source above.
- The H100 100→200 value (~38%) must be labelled "read from figure" and must not be presented as a paper number.
- Our E1 reproduces the trend but not the magnitude. Per CLAUDE.md rule 6, the discrepancy is recorded and not tuned away.
- Decision needed with the teammate: keep GBS 1536 as the main configuration and discuss the gap, or add a batch-size-aligned sensitivity analysis. E6 already provides the GBS sweep.
