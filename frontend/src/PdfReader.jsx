import { useEffect, useRef, useState } from "react";
import api, { getAllPages } from "./api";
import pdfWorkerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";

export default function PdfReader({ url, bookId, canSave }) {
  const container = useRef(null);
  const canvas = useRef(null);
  const [pdf, setPdf] = useState(null);
  const [page, setPage] = useState(1);
  const [requestedPage, setRequestedPage] = useState("");
  const [bookmarks, setBookmarks] = useState([]);
  const [message, setMessage] = useState("");

  useEffect(() => {
    let active = true;
    let loading;
    async function open() {
      try {
        const module = await import("pdfjs-dist");
        if (!active) return;
        module.GlobalWorkerOptions.workerSrc = pdfWorkerUrl;
        loading = module.getDocument({ url, disableRange: true, isEvalSupported: false });
        const document = await loading.promise;
        const data = canSave ? await api.get("/reading-progress/", { params: { book: bookId } }).then((result) => result.data).catch(() => null) : null;
        if (active) {
          const location = data?.results[0]?.location || "";
          const savedPage = /^pdf:(\d+)$/.exec(location);
          if (savedPage) setPage(Math.max(1, Math.min(document.numPages, Number(savedPage[1]))));
          setPdf(document);
        }
      } catch (error) {
        if (active) console.error("PDF could not open:", error);
        if (active) setMessage("Could not open this PDF. Try downloading it from the book page.");
      }
    }
    open();
    return () => { active = false; loading?.destroy(); };
  }, [url, bookId, canSave]);

  useEffect(() => {
    if (!canSave) return;
    getAllPages(`/bookmarks/?book=${bookId}`).then(setBookmarks).catch(() => {});
  }, [bookId, canSave]);

  useEffect(() => {
    if (!pdf) return;
    let active = true;
    let rendering;
    async function render() {
      try {
        const sheet = await pdf.getPage(page);
        if (!active) return;
        const width = Math.min(container.current.clientWidth, 850);
        const viewport = sheet.getViewport({ scale: width / sheet.getViewport({ scale: 1 }).width });
        canvas.current.width = Math.ceil(viewport.width);
        canvas.current.height = Math.ceil(viewport.height);
        rendering = sheet.render({ canvas: canvas.current, viewport });
        await rendering.promise;
      } catch {
        if (active) setMessage("Could not render this page.");
      }
    }
    render();
    const persist = canSave && window.setTimeout(() => {
      api.post("/reading-progress/", {
        book: Number(bookId), location: `pdf:${page}`,
        progress_percent: Math.round(page * 10000 / pdf.numPages) / 100,
      }).catch(() => setMessage("Could not save your reading progress."));
    }, 250);
    return () => { active = false; rendering?.cancel(); window.clearTimeout(persist); };
  }, [pdf, page, bookId, canSave]);

  const saved = bookmarks.find((bookmark) => bookmark.location === `pdf:${page}`);
  async function toggleBookmark() {
    try {
      if (saved) {
        await api.delete(`/bookmarks/${saved.id}/`);
        setBookmarks((items) => items.filter((item) => item.id !== saved.id));
      } else {
        const { data } = await api.post("/bookmarks/", { book: Number(bookId), location: `pdf:${page}`, label: `Page ${page}` });
        setBookmarks((items) => [...items, data]);
      }
    } catch { setMessage("Could not update bookmarks."); }
  }

  return <section ref={container} className="pdf-workspace">
    {message && <p role="status">{message}</p>}
    {!pdf && !message && <p role="status">Loading PDF…</p>}
    {pdf && <div className="book-actions pdf-controls">
      <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous page</button>
      <span>Page {page} of {pdf.numPages}</span>
      <button disabled={page >= pdf.numPages} onClick={() => setPage(page + 1)}>Next page</button>
      <form className="inline-form pdf-jump" onSubmit={(event) => {
        event.preventDefault();
        const target = Number(requestedPage);
        if (target >= 1 && target <= pdf.numPages) setPage(target);
      }}><label>Go to page<input type="number" min="1" max={pdf.numPages} value={requestedPage} onChange={(event) => setRequestedPage(event.target.value)} required /></label><button>Go</button></form>
      {canSave && <button aria-pressed={Boolean(saved)} onClick={toggleBookmark}>{saved ? "Remove bookmark" : "Bookmark page"}</button>}
    </div>}
    {bookmarks.length > 0 && <div className="book-actions" aria-label="PDF bookmarks">{bookmarks.filter((item) => /^pdf:\d+$/.test(item.location)).map((item) =>
      <button key={item.id} onClick={() => setPage(Math.min(pdf?.numPages || 1, Number(item.location.slice(4))))}>{item.label}</button>)}</div>}
    <canvas ref={canvas} hidden={!pdf} aria-label={pdf ? `PDF page ${page}` : "PDF"} />
    {pdf && <p><a href={url} download>Download PDF for your own reader</a></p>}
  </section>;
}
