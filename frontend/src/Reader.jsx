import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import ePub from "epubjs";
import api from "./api";
import PdfReader from "./PdfReader";

function Reader() {
  const { id } = useParams();
  const mount = useRef(null);
  const rendition = useRef(null);
  const [book, setBook] = useState(null);
  const [preferences, setPreferences] = useState({ theme: "light", font_size: 18, font_family: "serif", line_height: 1.6, margin: 24 });
  const [progress, setProgress] = useState(null);
  const [audioSpeed, setAudioSpeed] = useState(1);
  const [sleepTimer, setSleepTimer] = useState(0);

  const isLoggedIn = Boolean(localStorage.getItem("access"));
  const [resourceUrls, setResourceUrls] = useState(null);
  const [loadError, setLoadError] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    api.get(`/books/${id}/`, { signal: controller.signal })
      .then(({ data }) => setBook(data))
      .catch(() => {
        if (!controller.signal.aborted) setLoadError({ id, message: "Could not load this book." });
      });
    if (isLoggedIn) {
      api.get("/reader-preferences/", { signal: controller.signal })
        .then(({ data }) => setPreferences(data)).catch(() => {});
      api.get("/reading-progress/", { params: { book: id }, signal: controller.signal })
        .then(({ data }) => setProgress(data.results[0] || null)).catch(() => {});
    }
    return () => controller.abort();
  }, [id, isLoggedIn]);

  useEffect(() => {
    if (!book || String(book.id) !== id || book.public_domain) return;
    const controller = new AbortController();
    const objectUrls = [];
    const files = [book.epub_file || book.pdf_file, book.audio_file].filter(Boolean);
    Promise.all(files.map(async (file) => {
      const path = new URL(file, window.location.origin).pathname.replace(/^\/api/, "");
      const { data } = await api.get(path, { responseType: "blob", signal: controller.signal });
      if (controller.signal.aborted) return [];
      const url = URL.createObjectURL(data);
      objectUrls.push(url);
      return [file, url];
    }))
      .then((entries) => {
        if (!controller.signal.aborted) setResourceUrls({ id, urls: Object.fromEntries(entries) });
      })
      .catch(() => {
        if (!controller.signal.aborted) setLoadError({ id, message: "Could not open this book’s files. Check your access and try again." });
      });
    return () => {
      controller.abort();
      objectUrls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [book, id]);

  const urls = resourceUrls?.id === id ? resourceUrls.urls : null;
  const epub = book?.public_domain ? book.epub_file : urls?.[book?.epub_file];
  const pdf = book?.public_domain ? book.pdf_file : urls?.[book?.pdf_file];
  const audio = book?.public_domain ? book.audio_file : urls?.[book?.audio_file];

  useEffect(() => {
    if (!epub || !mount.current) return;
    const controller = new AbortController();
    let epubBook;
    let opening = false;

    async function openEpub() {
      try {
        const url = epub.startsWith("blob:") ? epub : new URL(epub, window.location.origin).pathname;
        const response = await fetch(url, { signal: controller.signal });
        if (!response.ok) throw new Error(`EPUB request returned HTTP ${response.status}`);
        const data = await response.arrayBuffer();
        if (controller.signal.aborted) return;

        epubBook = ePub();
        opening = true;
        try {
          await epubBook.open(data, "binary");
        } finally {
          opening = false;
        }
        if (controller.signal.aborted) {
          epubBook.destroy();
          return;
        }

        const renditionInstance = epubBook.renderTo(mount.current, {
          width: "100%",
          height: "70vh",
          allowScriptedContent: false,
        });
        rendition.current = renditionInstance;
        if (isLoggedIn) {
          renditionInstance.on("relocated", (location) => {
            api.post("/reading-progress/", {
              book: Number(id),
              location: location.start.cfi,
              progress_percent: Math.round(location.start.percentage * 10000) / 100,
            }).catch(() => {});
          });
        }
        const savedLocation = String(progress?.book) === id ? progress.location : undefined;
        await renditionInstance.display(savedLocation);
      } catch (error) {
        if (controller.signal.aborted) {
          epubBook?.destroy();
          return;
        }
        console.error("Could not open EPUB:", error);
        setLoadError({ id, message: "Could not open this EPUB. Go back and try opening the book again." });
      }
    }

    openEpub();
    return () => {
      controller.abort();
      rendition.current = null;
      if (!opening) {
        epubBook?.destroy();
        epubBook = undefined;
      }
    };
  }, [epub, id, progress, isLoggedIn]);

  const updatePreferences = (patch) => {
    const next = { ...preferences, ...patch };
    setPreferences(next);
    if (isLoggedIn) api.patch("/reader-preferences/", patch).catch(() => {});
  };
  const toggleFullscreen = () => document.querySelector(".reader-page")?.requestFullscreen?.();
  const startSleepTimer = (minutes) => {
    setSleepTimer(minutes);
    if (minutes) setTimeout(() => document.querySelector("audio")?.pause(), minutes * 60000);
  };

  if (loadError?.id === id) return <p className="status">{loadError.message}</p>;
  if (!book || String(book.id) !== id) return <p className="status">Loading reader…</p>;
  if (!book.pdf_file && !book.epub_file && !book.audio_file) return <section className="book-detail"><h1>{book.title}</h1><p>{book.source_url ? <a href={book.source_url} target="_blank" rel="noreferrer">Open the source edition</a> : "This book has no readable file yet."}</p><Link to={`/books/${id}`}>Back to book</Link></section>;
  return <section className={`reader-page theme-${preferences.theme}`} style={{ "--reader-size": `${preferences.font_size}px`, "--reader-font": preferences.dyslexia_friendly ? "Arial, sans-serif" : preferences.font_family, "--reader-line": preferences.line_height, "--reader-margin": `${preferences.margin}px` }}>
    <header className="reader-toolbar"><Link to={`/books/${id}`}>Back</Link><strong>{book.title}</strong><label>Theme<select value={preferences.theme} onChange={(e) => updatePreferences({ theme: e.target.value })}><option value="light">Light</option><option value="sepia">Sepia</option><option value="dark">Dark</option></select></label><label>Font size<input type="range" min="14" max="28" value={preferences.font_size} onChange={(e) => updatePreferences({ font_size: Number(e.target.value) })} /></label><button onClick={toggleFullscreen}>Full screen</button></header>
    {!book.public_domain && !urls && <p className="status">Loading files…</p>}
    {epub && <div ref={mount} className="epub-reader" aria-label="EPUB reader" />}
    {pdf && !epub && <PdfReader key={id} url={pdf} bookId={id} canSave={isLoggedIn} />}
    {audio && <section className="audio-reader"><audio controls src={audio} playbackRate={audioSpeed} /><label>Speed<select value={audioSpeed} onChange={(e) => setAudioSpeed(Number(e.target.value))}>{[0.75, 1, 1.25, 1.5, 2].map((speed) => <option key={speed}>{speed}</option>)}</select></label><label>Sleep timer<select value={sleepTimer} onChange={(e) => startSleepTimer(Number(e.target.value))}><option value="0">Off</option><option value="15">15 min</option><option value="30">30 min</option></select></label></section>}
  </section>;
}

export default Reader;
