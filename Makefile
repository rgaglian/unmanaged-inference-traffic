# Build the summary and the slide deck from the project README.
# Nothing in the PDFs is written by hand: edit docs/README.md, then run make.

PYTHON ?= python3
README := docs/README.md
SUMMARY := docs/unmanaged-inference-traffic.pdf
SLIDES := docs/unmanaged-inference-traffic-slides.pdf
SCRIPT := scripts/build_pdfs.py

.PHONY: all clean

all: $(SUMMARY) $(SLIDES)

$(SUMMARY) $(SLIDES) &: $(README) $(SCRIPT)
	@$(PYTHON) -c "import reportlab" 2>/dev/null || { echo "error: reportlab is required (python3 -m pip install reportlab)" >&2; exit 1; }
	$(PYTHON) $(SCRIPT) --readme $(README) --summary $(SUMMARY) --slides $(SLIDES)

clean:
	rm -f $(SUMMARY) $(SLIDES)
