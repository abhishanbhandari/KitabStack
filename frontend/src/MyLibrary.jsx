import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import api, { getAllPages } from "./api";
import { READING_STATES } from "./BookTools";
import BookCover from "./BookCover";

const libraryViews = [["saved", "Saved books"], ["shelves", "Reading shelves"], ["lists", "My lists"]];

function MyLibrary() {
  const [params] = useSearchParams();
  const view = params.get("view") || "saved";
  const [favourites, setFavourites] = useState([]);
  const [error, setError] = useState("");
  const [reading, setReading] = useState([]);
  const [lists, setLists] = useState([]);
  const [name, setName] = useState("");
  const [selected, setSelected] = useState({});

  const refreshLists = () => getAllPages("/shelves/").then(setLists);
  useEffect(() => {
    Promise.all([getAllPages("/reading-status/").then(setReading), refreshLists()])
      .catch(() => setError("Could not load your shelves or lists."));
  }, []);

  async function saveList(list, patch) {
    try { await api.patch(`/shelves/${list.id}/`, patch); await refreshLists(); }
    catch { setError("Could not update this list."); }
  }

  useEffect(() => {
    getAllPages("/favourites/")
      .then((items) => setFavourites(items))
      .catch(() => setError("Could not load your library."));
  }, []);

  return (
    <section className="platform-page">
      <h1>My Library</h1>
      <nav className="workspace-tabs" aria-label="My Library sections">
        {libraryViews.map(([key, label]) => <Link key={key} to={`?view=${key}`} aria-current={view === key ? "page" : undefined}>{label}</Link>)}
      </nav>
      {error && <p className="form-message error" role="alert">{error}</p>}
      {view === "shelves" && <div className="shelf-groups">{READING_STATES.map(([state, label]) => {
        const items = reading.filter((item) => item.state === state);
        return <section key={state} className="workspace-section"><h2>{label} <span className="quiet-count">{items.length}</span></h2>
          {items.length ? <ul className="workspace-list">{items.map((item) =>
            <li key={item.id}><Link to={`/books/${item.book}`}>{item.title}</Link></li>)}</ul> : <p>No books on this shelf.</p>}
        </section>;
      })}</div>}
      {view === "lists" && <section className="workspace-section"><h2>My lists</h2>
        <form className="inline-form platform-form" onSubmit={async (event) => {
          event.preventDefault();
          try { await api.post("/shelves/", { name }); setName(""); await refreshLists(); }
          catch { setError("Could not create the list. Choose a new name."); }
        }}><label>List name<input value={name} onChange={(event) => setName(event.target.value)} required maxLength={100} /></label><button>Create list</button></form>
        {lists.map((list) => <article className="workspace-row" key={list.id}>
          <h3>{list.name}</h3><p>{list.books.length} books</p>
          <label><input type="checkbox" checked={list.is_public} onChange={(event) => saveList(list, { is_public: event.target.checked })} /> Share this list publicly</label>
          {list.is_public && <p><Link to={`/lists/${list.id}`}>Open shareable list</Link></p>}
          {list.books.length > 0 && <details onToggle={async (event) => {
            if (!event.currentTarget.open || selected[list.id]) return;
            try {
              const entries = await Promise.all(list.books.map((id) => api.get(`/books/${id}/`).then(({ data }) => data)));
              setSelected((items) => ({ ...items, [list.id]: entries }));
            } catch { setError("Could not load this list."); }
          }}><summary>Manage books</summary>
            {(selected[list.id] || []).filter((book) => list.books.includes(book.id)).map((book) => <p key={book.id}>
              <Link to={`/books/${book.id}`}>{book.title}</Link>{" "}
              <button className="text-button" onClick={() => saveList(list, { books: list.books.filter((id) => id !== book.id) })}>Remove</button>
            </p>)}
          </details>}
        </article>)}
      </section>}
      {view === "saved" && <section className="workspace-section"><h2>Saved books</h2>
      {!error && favourites.length === 0 && <p className="status">You have not added any favourites yet.</p>}
      <div className="book-grid list-view">
        {favourites.map((favourite) => {
          const book = favourite.book_details;
          return <article key={favourite.id} className="book-card">
            <Link to={`/books/${book.id}`} className="card-art" aria-label={book.title}>
              <BookCover book={book} loading="lazy" />
            </Link>
            <div className="card-summary">
              <h3><Link to={`/books/${book.id}`}>{book.title}</Link></h3>
              <p>{book.author_name}</p>
              <p className="book-meta">{(book.category_names || []).join(" / ")}</p>
            </div>
          </article>;
        })}
      </div>
      </section>}
    </section>
  );
}

export default MyLibrary;
