import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import api, { getAllPages } from "./api";
import BookCover from "./BookCover";
import { readHistory, saveHistory } from "./readingHistory";

const PAGE_SIZE = 5;
const FORMATS = [["pdf", "PDF"], ["epub", "EPUB"], ["audio", "Audiobook"]];
const getFormats = (book) => [
  book.pdf_file && "PDF",
  book.epub_file && "EPUB",
  book.audio_file && "Audio",
].filter(Boolean);

function BookList() {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const { hash } = useLocation();
  const [books, setBooks] = useState([]);
  const [authors, setAuthors] = useState([]);
  const [featured, setFeatured] = useState(null);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [categories, setCategories] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [favourites, setFavourites] = useState([]);
  const [pendingBook, setPendingBook] = useState(null);
  const [view, setView] = useState("list");
  const [recent, setRecent] = useState(readHistory);
  const [surprisePending, setSurprisePending] = useState(false);
  const signedIn = Boolean(localStorage.getItem("access"));
  const page = Number(params.get("page")) || 1;
  const search = params.get("search") || "";
  const selectedSubject = params.get("categories") || "";
  const sort = params.get("ordering") || "-created_at";

  useEffect(() => {
    if (hash === "#subjects") document.getElementById("subjects")?.scrollIntoView();
  }, [hash]);

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([getAllPages("/authors/"), getAllPages("/categories/")])
      .then(([authorList, subjectList]) => {
        if (!controller.signal.aborted) {
          setAuthors(authorList);
          setCategories(subjectList);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setMessage("Could not load the author and subject lists.");
      });
    api.get("/books/", { params: { public_domain: true, media_format: "epub", ordering: "-created_at" }, signal: controller.signal })
      .then(({ data }) => setFeatured(data.results.find((book) => book.cover_image) || null))
      .catch(() => {});
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!signedIn) return;
    let active = true;
    getAllPages("/favourites/").then((items) => {
      if (active) setFavourites(items);
    }).catch(() => {});
    return () => { active = false; };
  }, [signedIn]);

  useEffect(() => {
    const controller = new AbortController();
    const query = Object.fromEntries(params);
    query.ordering ||= "-created_at";
    setLoading(true);
    setError("");
    const timer = window.setTimeout(() => {
      api.get("/books/", { params: query, signal: controller.signal })
        .then(({ data }) => {
          setBooks(data.results);
          setTotal(data.count);
        })
        .catch(() => {
          if (!controller.signal.aborted) setError("The catalog could not load. Try changing a filter or refreshing.");
        })
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false);
        });
    }, params.has("search") ? 180 : 0);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [params]);

  function changeFilter(name, value, replace = false) {
    setParams((current) => {
      const next = new URLSearchParams(current);
      if (name !== "page") next.delete("page");
      if (value) next.set(name, value);
      else next.delete(name);
      return next;
    }, { replace });
  }

  function rememberBook(book) {
    const next = [book, ...recent.filter((item) => item.id !== book.id)].slice(0, 6);
    setRecent(next);
    saveHistory(next);
  }

  async function toggleFavourite(bookId) {
    const existing = favourites.find((item) => item.book === bookId);
    setPendingBook(bookId);
    setMessage("");
    try {
      if (existing) {
        await api.delete(`/favourites/${existing.id}/`);
        setFavourites((items) => items.filter((item) => item.id !== existing.id));
      } else {
        const response = await api.post("/favourites/", { book: bookId });
        setFavourites((items) => [...items, response.data]);
      }
    } catch {
      setMessage("Could not update your saved books.");
    } finally {
      setPendingBook(null);
    }
  }

  async function surpriseMe() {
    setSurprisePending(true);
    setMessage("");
    try {
      const { data } = await api.get("/books/", { params: { public_domain: true } });
      if (!data.count) {
        setMessage("There are no public-domain books in the catalog yet.");
        return;
      }
      const index = Math.floor(Math.random() * data.count);
      const chosenPage = Math.floor(index / PAGE_SIZE) + 1;
      const results = chosenPage === 1 ? data.results : (await api.get("/books/", {
        params: { public_domain: true, page: chosenPage },
      })).data.results;
      const book = results[index % PAGE_SIZE] || results[0];
      rememberBook(book);
      navigate(`/books/${book.id}`);
    } catch {
      setMessage("Could not find a book right now. Please try again.");
    } finally {
      setSurprisePending(false);
    }
  }

  const pageCount = Math.ceil(total / PAGE_SIZE);

  return (
    <div className="library-home">
      <header className={`catalog-header${featured && !search ? " has-featured-edition" : ""}`}>
        <div className="catalog-title"><h1>Catalog</h1>
        <form className="catalog-search" onSubmit={(event) => {
          event.preventDefault();
          document.getElementById("catalog")?.scrollIntoView();
        }} role="search">
          <label className="visually-hidden" htmlFor="catalog-query">Search the catalog</label>
          <input id="catalog-query" type="search" placeholder="Search by title, author, or subject" value={search}
            onChange={(event) => changeFilter("search", event.target.value, true)} />
          <button type="submit">Search</button>
        </form></div>
        {featured && !search && <Link to={`/books/${featured.id}`} className="edition-spotlight" onClick={() => rememberBook(featured)}>
          <BookCover book={featured} />
          <span><span className="edition-kicker">From the collection</span><strong>{featured.title}</strong><span>{featured.author_name}</span></span>
        </Link>}
      </header>

      {message && <p className="form-message error" role="status">{message}</p>}
      <section id="subjects" className="subjects">
        <h2>Browse by subject</h2>
        <div className="subject-links">
          <button type="button" aria-pressed={!selectedSubject} onClick={() => changeFilter("categories", "")}>All subjects</button>
          {categories.map((item) => <button key={item.id} type="button"
            aria-pressed={selectedSubject === String(item.id)} onClick={() => changeFilter("categories", String(item.id))}>{item.name}</button>)}
        </div>
      </section>

      <section className="catalog-layout" id="catalog" aria-label="Book catalog">
        <button type="button" className="secondary-button mobile-filter-toggle" aria-expanded={filtersOpen} aria-controls="catalog-filters"
          onClick={() => setFiltersOpen(!filtersOpen)}>{filtersOpen ? "Hide filters" : "Show filters"}</button>
        <aside id="catalog-filters" className={`catalog-filters${filtersOpen ? " filters-open" : ""}`} aria-label="Catalog filters">
          <div className="filter-heading"><h2>Filters</h2>
            {params.size > 0 && <button type="button" className="text-button" onClick={() => setParams({})}>Clear all</button>}
          </div>
          <label>Author<select value={params.get("author") || ""} onChange={(event) => changeFilter("author", event.target.value)}>
            <option value="">All authors</option>
            {authors.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select></label>
          <label>Language<input type="text" value={params.get("language") || ""} placeholder="Any language"
            onChange={(event) => changeFilter("language", event.target.value, true)} /></label>
          <label>Format<select value={params.get("media_format") || ""} onChange={(event) => changeFilter("media_format", event.target.value)}>
            <option value="">All formats</option>
            {FORMATS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select></label>
          <details className="advanced-search" open={["title", "author_name", "isbn", "year_from", "year_to"].some((field) => params.has(field)) || undefined}>
            <summary>Advanced search</summary>
            {[["title", "Title contains"], ["author_name", "Author name"], ["isbn", "ISBN"], ["year_from", "Published from", "number"], ["year_to", "Published through", "number"]].map(([name, label, type]) =>
              <label key={name}>{label}<input type={type || "text"} value={params.get(name) || ""}
                onChange={(event) => changeFilter(name, event.target.value, true)} /></label>)}
          </details>
          <label>Availability<select value={params.get("availability") || ""} onChange={(event) => changeFilter("availability", event.target.value)}>
            <option value="">Any availability</option><option value="available">Available</option><option value="borrowed">Borrowed</option>
          </select></label>
          <label className="checkbox-filter"><input type="checkbox" checked={params.get("public_domain") === "true"}
            onChange={(event) => changeFilter("public_domain", event.target.checked ? "true" : "")} /> Public domain only</label>
        </aside>
        <div className="catalog-results" aria-busy={loading}>
          <div className="catalog-toolbar">
            <div><h2>{params.has("work") ? "Available editions" : search ? "Search results" : "Books"}</h2>
              <p role="status">{loading ? "Loading books…" : `${total} ${total === 1 ? "book" : "books"}`}</p></div>
            <div className="catalog-controls">
              <label className="visually-hidden" htmlFor="catalog-sort">Sort books</label>
              <select id="catalog-sort" value={sort} onChange={(event) => changeFilter("ordering", event.target.value)}>
                <option value="-created_at">Recently added</option><option value="title">Title A–Z</option><option value="-rating">Top rated</option>
              </select>
              <div className="view-toggle" aria-label="Catalog view">
                <button type="button" aria-pressed={view === "grid"} onClick={() => setView("grid")}>Grid</button>
                <button type="button" aria-pressed={view === "list"} onClick={() => setView("list")}>List</button>
              </div>
            </div>
          </div>
          {error && <p className="form-message error" role="alert">{error}</p>}
          {!loading && !error && books.length === 0 && <p className="empty-state">No books match these filters.</p>}
          {!error && <div className={`book-grid ${view}-view`}>
            {books.map((book) => {
              const saved = favourites.some((item) => item.book === book.id);
              return <article key={book.id} className="book-card">
                <Link to={`/books/${book.id}`} aria-label={book.title} className="card-art" onClick={() => rememberBook(book)}>
                  <BookCover book={book} loading="lazy" />
                </Link>
                <div className="card-summary">
                  <h3><Link to={`/books/${book.id}`} onClick={() => rememberBook(book)}>{book.title}</Link></h3>
                  <p className="book-author">{book.author_name}</p>
                  <p className="book-meta">{[book.edition_name, book.publication_year, book.language, ...getFormats(book), book.average_rating ? `${book.average_rating} / 5` : null].filter(Boolean).join(" · ")}</p>
                  {view === "list" && book.category_names?.length > 0 && <p className="book-subjects">{book.category_names.join(", ")}</p>}
                  {signedIn && <button type="button" className="text-button" aria-pressed={saved} disabled={pendingBook !== null}
                    onClick={() => toggleFavourite(book.id)}>{saved ? "Saved" : "Save book"}</button>}
                </div>
              </article>;
            })}
          </div>}
          {!error && pageCount > 1 && <nav className="pagination" aria-label="Catalog pages">
            <button type="button" disabled={page <= 1 || loading} onClick={() => changeFilter("page", String(page - 1))}>Previous</button>
            <span>Page {page} of {pageCount}</span>
            <button type="button" disabled={page >= pageCount || loading} onClick={() => changeFilter("page", String(page + 1))}>Next</button>
          </nav>}
        </div>
      </section>
      <button type="button" className="text-button random-book" disabled={surprisePending} onClick={surpriseMe}>Random book</button>
      {recent.length > 0 && <section className="recent-strip"><h2>Recently viewed</h2>
        {recent.map((book) => <Link key={book.id} to={`/books/${book.id}`}>{book.title}</Link>)}
      </section>}
    </div>
  );
}

export default BookList;
