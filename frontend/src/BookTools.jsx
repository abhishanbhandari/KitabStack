import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { getAllPages } from "./api";

export const READING_STATES = [
  ["want", "Want to read"],
  ["reading", "Currently reading"],
  ["finished", "Finished"],
];

export default function BookTools({ book }) {
  const [statuses, setStatuses] = useState([]);
  const [lists, setLists] = useState([]);
  const [issue, setIssue] = useState("");
  const [reports, setReports] = useState([]);
  const [notice, setNotice] = useState("");
  const signedIn = Boolean(localStorage.getItem("access"));
  useEffect(() => {
    if (!signedIn) return;
    let active = true;
    Promise.all([getAllPages("/reading-status/"), getAllPages("/shelves/"), getAllPages("/catalog-issues/")])
      .then(([reading, shelves, feedback]) => {
        if (active) { setStatuses(reading); setLists(shelves); setReports(feedback.filter((record) => record.book === book.id)); }
      }).catch(() => {});
    return () => { active = false; };
  }, [book.id, signedIn]);

  const reading = statuses.find((record) => record.book === book.id);
  async function updateState(state) {
    try {
      if (!state && reading) {
        await api.delete(`/reading-status/${reading.id}/`);
        setStatuses((items) => items.filter((item) => item.id !== reading.id));
      } else if (state) {
        const { data } = await api.post("/reading-status/", { book: book.id, state });
        setStatuses((items) => [...items.filter((item) => item.book !== book.id), data]);
      }
    } catch { setNotice("Could not save the reading status."); }
  }

  if (!signedIn) return <p><Link to="/login">Sign in</Link> to track your reading, use lists, or report a problem.</p>;
  return <section className="book-tools">
    <div className="book-actions">
      <label>Reading shelf<select value={reading?.state || ""} onChange={(event) => updateState(event.target.value)}>
        <option value="">Choose a shelf</option>{READING_STATES.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
      </select></label>
      {lists.length ? <label>Add to a list<select value="" onChange={async (event) => {
        const selected = lists.find((shelf) => shelf.id === Number(event.target.value));
        if (!selected) return;
        try {
          const { data } = await api.patch(`/shelves/${selected.id}/`, { books: [...new Set([...selected.books, book.id])] });
          setLists((items) => items.map((item) => item.id === data.id ? data : item));
          setNotice(`Added to ${data.name}.`);
        } catch { setNotice("Could not add the book to this list."); }
      }}><option value="">Choose a list</option>{lists.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        : <Link to="/my-library">Create a list in My Library</Link>}
    </div>
    <details className="review">
      <summary>Report a catalog issue</summary>
      <form className="platform-form inline-form" onSubmit={async (event) => {
        event.preventDefault();
        try {
          const { data } = await api.post("/catalog-issues/", { book: book.id, reason: issue });
          setReports((items) => [data, ...items]); setIssue(""); setNotice("Report sent to catalog staff.");
        } catch { setNotice("Could not submit the report."); }
      }}>
        <label>What needs correcting?<textarea required maxLength={500} value={issue} onChange={(event) => setIssue(event.target.value)} /></label>
        <button>Send report</button>
      </form>
      {reports.map((report) => <p key={report.id}>{report.reason} · {report.status}{report.resolution && ` · ${report.resolution}`}</p>)}
    </details>
    {notice && <p role="status">{notice}</p>}
  </section>;
}
