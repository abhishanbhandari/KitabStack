import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import api, { getAllPages } from "./api";

const sections = [["overview", "Overview"], ["reports", "Reports"], ["history", "Edit history"], ["import", "CSV import"]];

export default function StaffRoom() {
  const [params] = useSearchParams();
  const section = params.get("section") || "overview";
  const [stats, setStats] = useState(null);
  const [issues, setIssues] = useState([]);
  const [edits, setEdits] = useState([]);
  const [account, setAccount] = useState(null);
  const [authors, setAuthors] = useState([]);
  const [catalog, setCatalog] = useState([]);
  const [notice, setNotice] = useState("");
  const [csv, setCsv] = useState("");
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(() => Promise.all([
    api.get("/staff/summary/"), api.get("/catalog-issues/"), api.get("/catalog-edits/"),
    api.get("/profile/"), getAllPages("/authors/"), getAllPages("/books/"),
  ]).then(([summary, reports, audit, profile, authorList, books]) => {
    setStats(summary.data); setIssues(reports.data.results); setEdits(audit.data.results);
    setAccount(profile.data); setAuthors(authorList); setCatalog(books);
  }), []);
  useEffect(() => {
    refresh().catch(() => setNotice("The staff workspace could not be loaded."));
  }, [refresh]);

  async function run(request, success) {
    setBusy(true);
    try { await request(); setNotice(success); await refresh(); }
    catch (error) { setNotice(error.response?.data?.detail || "The request failed. Check the fields and try again."); }
    finally { setBusy(false); }
  }

  async function importBooks(commit) {
    setBusy(true);
    try {
      const { data } = await api.post("/staff/import/", { csv, commit });
      setPreview(data);
      if (commit) { setCsv(""); setNotice(`Imported ${data.created} books.`); await refresh(); }
    } catch (error) {
      const detail = error.response?.data;
      if (detail?.rows) setPreview(detail);
      setNotice(detail?.csv?.[0] || "The catalog import could not be completed.");
    } finally { setBusy(false); }
  }

  return <section className="platform-page">
    <div className="workspace-heading"><div><h1>Staff workspace</h1><p>{account?.username && `Signed in as ${account.username}`}</p></div>
      <div className="workspace-actions"><a href="/admin/">Django admin</a><Link className="button-link" to="/add-book">Add a book</Link></div>
    </div>
    <nav className="workspace-tabs" aria-label="Staff workspace sections">{sections.map(([key, label]) =>
      <Link key={key} aria-current={section === key ? "page" : undefined} to={`?section=${key}`}>{label}</Link>)}</nav>
    {notice && <p className="form-message" role="status">{notice}</p>}
    {section === "overview" && <><div className="staff-stats">
      {stats && [
        ["Catalog books", "total", "/books"],
        ["Missing covers", "missing_cover", "/books?missing_cover=true"],
        ["Missing reading files", "missing_file", "/books?missing_file=true"],
        ["Open reports", "open_issues", "?section=reports"],
      ].map(([name, field, url]) => <article key={field}><strong>{stats[field]}</strong><Link to={url}>{name}</Link></article>)}
    </div>

    <div className="workspace-split staff-tools">
      <form className="platform-form workspace-section" onSubmit={(event) => {
        event.preventDefault();
        const fields = new FormData(event.currentTarget);
        run(() => api.post("/works/", { title: fields.get("title"), author: fields.get("author") }), "Work created. Assign its editions from Edit book.");
      }}>
        <h2>Create a work</h2>
        <label>Work title<input name="title" required /></label>
        <label>Author<select name="author" required><option value="">Choose author</option>
          {authors.map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}</select></label>
        <button disabled={busy}>Create work</button>
      </form>

      <form className="platform-form workspace-section" onSubmit={(event) => {
        event.preventDefault();
        const fields = new FormData(event.currentTarget);
        run(() => api.post("/collections/", { name: fields.get("name"), description: fields.get("description"), books: fields.getAll("books") }), "Collection published.");
      }}>
        <h2>Publish a collection</h2>
        <label>Name<input name="name" required /></label>
        <label>Description<textarea name="description" /></label>
        <label>Books<select name="books" multiple size={5}>
          {catalog.map((book) => <option value={book.id} key={book.id}>{book.title}</option>)}</select></label>
        <button disabled={busy}>Publish collection</button>
      </form>
    </div></>}

    {section === "reports" && <section id="reports" className="workspace-section"><h2>Catalog reports</h2>
      {!issues.length && <p>No reports yet.</p>}
      {issues.map((issue) => <article className="workspace-row" key={issue.id}>
        <Link to={`/books/${issue.book}`}>{issue.title}</Link><p>{issue.reason}</p>
        {issue.status === "open" ? <form className="platform-form inline-form" onSubmit={(event) => {
          event.preventDefault();
          const resolution = new FormData(event.currentTarget).get("resolution");
          run(() => api.patch(`/catalog-issues/${issue.id}/resolve/`, { status: "resolved", resolution }), "Report resolved.");
        }}><label>Resolution<input name="resolution" required maxLength={500} /></label><button disabled={busy}>Resolve</button></form>
        : <p>Resolved · {issue.resolution}</p>}
      </article>)}
      <p>Readers can view their own reports on the book feedback page.</p>
    </section>}

    {section === "history" && <section className="workspace-section"><h2>Recent catalog edits</h2>
      {!edits.length && <p>No recorded edits yet.</p>}
      {edits.map((edit) => <details className="workspace-row" key={edit.id}>
        <summary>{edit.title} · {edit.action} · {edit.actor || "Former account"} · {new Date(edit.created_at).toLocaleString()}</summary>
        <dl>{Object.entries(edit.changes).map(([field, change]) => <div key={field}><dt>{field.replaceAll("_", " ")}</dt>
          <dd>{JSON.stringify(change.before)} → {JSON.stringify(change.after)}</dd></div>)}</dl>
      </details>)}
    </section>}

    {section === "import" && <section className="workspace-section"><h2>Import catalog CSV</h2>
      <p>Required columns are title, author, and categories. Use numeric IDs and separate category IDs with a vertical bar. The Django admin shows the records and IDs.</p>
      <label>Choose CSV file<input type="file" accept=".csv,text/csv" onChange={async (event) => {
        const file = event.target.files[0];
        if (file && file.size <= 150000) { setCsv(await file.text()); setPreview(null); }
      }} /></label>
      <label>CSV content<textarea value={csv} onChange={(event) => { setCsv(event.target.value); setPreview(null); }} placeholder={"title,author,categories\nA new title,1,1|2"} /></label>
      <div className="book-actions"><button disabled={!csv || busy} onClick={() => importBooks(false)}>Preview rows</button>
      <button disabled={busy || !preview?.rows?.length || Boolean(preview.created) || preview.rows.some((row) => Object.keys(row.errors).length)}
        onClick={() => importBooks(true)}>Import books</button></div>
      {preview && <ul className="plain-book-list">{preview.rows.map((row) => <li key={row.line}>Row {row.line} · {row.title} · {Object.values(row.errors).flat().join(" ") || "Ready"}</li>)}</ul>}
    </section>}
  </section>;
}
