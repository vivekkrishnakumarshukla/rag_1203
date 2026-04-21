# Generic architecture

The repo uses generic UI concepts:

- **contexts**: discovered pages/routes/popups/frames
- **actions**: click, fill, select, upload, verify, open, wait, switch_popup, switch_frame
- **targets**: user-facing phrases from testcase steps
- **locator specs**: JSON-serializable descriptions that can be resolved into Playwright locators
- **registry**: per-step mapping result used by test generation

The pageObject generator always prefers:
1. existing reusable method
2. newly generated reusable method backed by live DOM
3. direct Playwright fallback statement
4. explicit unmapped error
