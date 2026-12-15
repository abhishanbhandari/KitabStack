import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { getAllPages } from "./api";
import BookCover from "./BookCover";
import { readHistory } from "./readingHistory";

function Dashboard() {
  const [data, setData] = useState({ progress: [], loans: [], wishlist: [], notifications: [], goal: null });
  const [error, setError] = useState("");
  const [saved, setSaved] = useState([]);
  const [finished, setFinished] = useState([]);
  const [recent] = useState(readHistory);

  useEffect(() => {
    getAllPages("/favourites/").then(setSaved).catch(() => {});
    getAllPages("/reading-status/").then((items) => setFinished(items.filter((item) => item.state === "finished"))).catch(() => {});
    Promise.all([getAllPages("/reading-progress/"), getAllPages("/loans/"), getAllPages("/wishlist/"), getAllPages("/notifications/"), api.get("/reading-goal/")])
      .then(([progress, loans, wishlist, notifications, goal]) => setData({ progress, loans, wishlist, notifications, goal: goal.data }))
      .catch(() => setError("Some dashboard information could not be loaded."));
  }, []);

  const markRead = (notification) => api.patch(`/notifications/${notification.id}/`, { read: true }).then(() => setData((current) => ({ ...current, notifications: current.notifications.map((item) => item.id === notification.id ? { ...item, read: true } : item) })));

  const inProgress = data.progress.filter((item) => Number(item.progress_percent) < 100 && !finished.some((book) => book.book === item.book));
  return <section className="platform-page">
    <div className="workspace-heading"><h1>Reading dashboard</h1><Link to="/my-library">My Library</Link></div>
    {error && <p className="form-message error" role="alert">{error}</p>}
    <div className="workspace-split">
      <div>
        <section className="workspace-section">
          <h2>Continue reading</h2>
          {!inProgress.length && <p>No books in progress. <Link to="/books">Browse the catalog</Link></p>}
          {inProgress.slice(0, 4).map((item) => <div className="reading-entry" key={item.id}>
            <div className="reading-cover">{item.book_details && <BookCover book={item.book_details} />}</div>
            <div><Link to={`/books/${item.book}/read`}>{item.book_details?.title || `Book #${item.book}`}</Link>
              <p>{item.progress_percent}% read</p>
              <progress value={Number(item.progress_percent)} max={100} aria-label={`Progress for ${item.book_details?.title || "book"}`} />
            </div>
          </div>)}
        </section>
        <section className="workspace-section">
          <h2>Recently viewed</h2>
          {recent.length ? <ul className="workspace-list">{recent.slice(0, 4).map((item) => <li key={item.id}><Link to={`/books/${item.id}`}>{item.title}</Link></li>)}</ul> : <p>No recent views on this device.</p>}
        </section>
        <section className="workspace-section">
          <h2>Notifications</h2>
          {data.notifications.length ? <ul className="workspace-list">{data.notifications.slice(0, 4).map((item) => <li key={item.id}>
            <span>{item.title}</span>{!item.read && <button className="text-button" onClick={() => markRead(item).catch(() => setError("Could not mark the notification as read."))}>Mark as read</button>}
          </li>)}</ul> : <p>No new notifications.</p>}
        </section>
      </div>
      <aside>
        <section className="workspace-section">
          <h2>Reading goal</h2>
          <p>{data.goal ? `${finished.length} of ${data.goal.books_target} books finished` : "Loading…"}</p>
          <progress value={finished.length} max={data.goal?.books_target || 1} aria-label="Reading goal" />
        </section>
        <section className="workspace-section">
          <h2>Saved books</h2>
          <ul className="workspace-list">{saved.slice(0, 4).map((item) => <li key={item.id}><Link to={`/books/${item.book}`}>{item.book_details.title}</Link></li>)}</ul>
          <Link to="/my-library">View saved books</Link>
        </section>
        <section className="workspace-section">
          <h2>Finished</h2>
          {finished.length ? <ul className="workspace-list">{finished.slice(0, 4).map((item) => <li key={item.id}><Link to={`/books/${item.book}`}>{item.title}</Link></li>)}</ul> : <p>No finished books.</p>}
        </section>
        <section className="workspace-section"><h2>Loans and wishlist</h2>
          {data.loans.length ? <ul className="workspace-list">{data.loans.map((item) => <li key={item.id}>
            <Link to={`/books/${item.book}`}>Book #{item.book}</Link><span>Due {new Date(item.due_at).toLocaleDateString()}</span>
          </li>)}</ul> : <p>No active loans.</p>}
          {data.wishlist.length ? <ul className="workspace-list">{data.wishlist.map((item) => <li key={item.id}><Link to={`/books/${item.book}`}>Book #{item.book}</Link></li>)}</ul> : <p>Your wishlist is empty.</p>}
        </section>
      </aside>
    </div>
  </section>;
}

export default Dashboard;
