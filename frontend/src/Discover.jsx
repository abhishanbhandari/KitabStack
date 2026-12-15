import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import api, { getAllPages } from "./api";
import Profile from "./Profile";

export function PublicReader() {
  const { username } = useParams();
  return <Profile key={username} publicUsername={username} />;
}

export function BookLinks({ ids }) {
  const [books, setBooks] = useState([]);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    Promise.all(ids.map((id) => api.get(`/books/${id}/`, { signal: controller.signal }).then(({ data }) => data)))
      .then(setBooks).catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [ids]);
  if (failed) return <p role="alert">Could not load the books.</p>;
  return books.length ? <ul className="plain-book-list">{books.map((book) => <li key={book.id}>
    <Link to={`/books/${book.id}`}>{book.title}</Link><span>{book.edition_name || book.author_name}</span>
  </li>)}</ul> : <p role="status">{ids.length ? "Loading books…" : "No books on this list yet."}</p>;
}

export default function Discover({ kind }) {
  const { id } = useParams();
  const [data, setData] = useState(null);
  const [error, setError] = useState(false);
  const [editions, setEditions] = useState([]);
  useEffect(() => {
    let active = true;
    const lookup = id ? api.get(`/${kind}/${id}/`).then(({ data }) => data) : getAllPages(`/${kind}/`);
    if (id && (kind === "authors" || kind === "works")) {
      const relation = kind === "authors" ? "author" : "work";
      api.get("/books/", { params: { [relation]: id, ordering: "title" } })
        .then(({ data: result }) => { if (active) setEditions(result.results); }).catch(() => {});
    }
    lookup.then((result) => { if (active) setData(result); }).catch(() => { if (active) setError(true); });
    return () => { active = false; };
  }, [id, kind]);
  if (error) return <p role="alert">This page could not be loaded.</p>;
  if (!data) return <p role="status">Loading…</p>;
  if (!id) return <section className="platform-page"><h1>Collections</h1>
    {!data.length && <p>No collections have been published yet.</p>}
    <ul className="collection-index">{data.map((item) => <li className="workspace-row" key={item.id}>
      <div><h2><Link to={`/collections/${item.id}`}>{item.name}</Link></h2><p>{item.description}</p></div>
      <span className="quiet-count">{item.books.length} {item.books.length === 1 ? "book" : "books"}</span>
    </li>)}</ul>
  </section>;
  return <section className="platform-page">
    <h1>{data.name || data.title}</h1>
    {data.bio && <p>{data.bio}</p>}{data.description && <p>{data.description}</p>}
    {data.author_name && <Link to={`/authors/${data.author}`}>{data.author_name}</Link>}
    {kind === "authors" && <Link className="button-link" to={`/books?author=${id}`}>Browse this author’s books</Link>}
    {kind === "works" && <p><Link className="button-link" to={`/books?work=${id}`}>Compare editions</Link></p>}
    {editions.length > 0 && <ul className="plain-book-list">{editions.map((book) =>
      <li key={book.id}><Link to={`/books/${book.id}`}>{book.title}</Link><span>{book.edition_name || book.language}</span></li>)}</ul>}
    {data.books && <BookLinks ids={data.books} />}
  </section>;
}
