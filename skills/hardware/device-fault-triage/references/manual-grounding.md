# Grounding a device diagnosis in the manufacturer's manual

Get the manual as text and as images. Both are needed: text for the troubleshooting tables, images for the part-partition map.

## Where manuals live

- Vendor product pages have a support/downloads section. Fetch the product page HTML and pull image and PDF URLs off it:
  ```bash
  curl -sL 'https://www.vendor.example/product/model-x' | grep -oE 'https?://[^" ]+\.(png|jpg|jpeg|pdf|webp)' | sort -u
  ```
- Many manuals are split into one HTML page per section with a predictable filename, plus a single PDF. Both are usually on the same host.
- The same manual is often mirrored on a second domain (e.g. a regional site and a global site). If one host starts returning 403 partway through a bulk fetch, switch to the mirror rather than re-fetching the same host.

## Pulling the section pages

Kenwood-style manuals use `Body_<CODE>_00-<N>.html` per section. The numbering is not the chapter order, so scan a range and tag each page:

```bash
BASE='https://manual.example/ce/im123/English(en)/'
OUT=manual_pages.txt
: > "$OUT"
for i in $(seq 1 160); do
  echo "===PAGE $i" >> "$OUT"
  curl -sL --max-time 10 "${BASE}Body_IM123_00-${i}.html" \
    | sed -e 's/<[^>]*>/ /g' | tr -s ' \n' ' ' >> "$OUT"
done
```

Then grep the one file instead of refetching:

```bash
grep -oiE '.{200}lock.{300}' manual_pages.txt   # locate a keyword with context
```

Pitfall: `sed 's/<[^>]*>/ /g'` also eats content inside `<script>`, so strip script blocks first when a page shows duplicated navigation text.

Pitfall: a manual of ~160 pages at one request per page takes minutes. Fetch once into a file, then do all searching locally.

## Extracting the sections that matter

- Troubleshooting table: usually the last numbered chapter. Search for the chapter title, take the LAST occurrence, because the table of contents repeats it earlier.
- Front matter: "Before use", "Important information", "Cleaning the connector", "How to reset your unit", "Precautions".
- Component names: usually chapter 3 or 4, a numbered list of parts.

## Reading the diagrams

Diagrams carry the partition map. Download the illustration files referenced by the section pages and read them with the vision tool:

```bash
curl -sL -o img.png "$BASE/images/SomeDiagram_ref.png"
```

Ask vision the specific question you need answered, e.g. "is the LCD on the detachable panel or in the fixed body part", "where is the reset hole relative to the connector", "does the panel slide in or clip on". One targeted question per image beats one broad question.

Product photos from the vendor site answer the same partition question from the outside: a photo of the unit with the panel removed shows which module carries the display.

## Finding the part for the fallback

Search the part name plus the model for the panel or module, then the marketplace listing for street price. Check the listing images for the exact variant. Note in the reply that trim and legends differ between variants even on the same chassis.
