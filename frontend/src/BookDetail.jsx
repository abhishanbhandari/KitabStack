import { useState, useEffect } from "react";
import { Link, useParams, useNavigate } from "react-router-dom";
import api, { getAllPages } from "./api";
import BookTools from "./BookTools";
import BookCover from "./BookCover";

function BookDetail() {
  const { id } = useParams();
  const [book, setBook] = useState(null);
  const [related, setRelated] = useState([]);
  const [loadFailure, setLoadFailure] = useState(null);
  const [currentUser, setCurrentUser] = useState(null);
  const [favourite, setFavourite] = useState(null);
  const [reviews, setReviews] = useState([]);
  const [myReview, setMyReview] = useState(null);
  const [rating, setRating] = useState("5");
  const [comment, setComment] = useState("");
  const navigate = useNavigate();
  const isLoggedIn = !!localStorage.getItem("access");

  useEffect(() => {
    const controller = new AbortController();
    api.get(`/books/${id}/related/`, { signal: controller.signal }).then(({ data }) => setRelated(data)).catch(() => {});
    api
      .get(`/books/${id}/`, { signal: controller.signal })
      .then((response) => {
        setBook(response.data);
      })
      .catch((error) => {
        if (!controller.signal.aborted) setLoadFailure({
          id,
          message: error.response?.status === 404 ? "Book not found." : "Could not load this book.",
        });
      });
    return () => controller.abort();
  }, [id]);

  useEffect(() => {
    if (!isLoggedIn) return;

    api.get("/profile/")
      .then((response) => setCurrentUser(response.data))
      .catch(() => setCurrentUser(null));
  }, [isLoggedIn]);

  useEffect(() => {
    if (!isLoggedIn) return;

    getAllPages("/favourites/")
      .then((items) => setFavourite(items.find((item) => item.book === Number(id)) || null))
      .catch(() => setFavourite(null));
  }, [id, isLoggedIn]);

  useEffect(() => {
    api.get("/reviews/", { params: { book: id } })
      .then((response) => setReviews(response.data.results))
      .catch(() => setReviews([]));
  }, [id]);

  useEffect(() => {
    if (!currentUser) return;
    const existing = reviews.find((review) => review.user === currentUser.id);
    setMyReview(existing || null);
    if (existing) {
      setRating(String(existing.rating));
      setComment(existing.comment);
    }
  }, [currentUser, reviews]);

  const toggleFavourite = async () => {
    try {
      if (favourite) {
        await api.delete(`/favourites/${favourite.id}/`);
        setFavourite(null);
      } else {
        const response = await api.post("/favourites/", { book: Number(id) });
        setFavourite(response.data);
      }
    } catch {
      alert("Could not update your favourites.");
    }
  };

  const handleDelete = async () => {
    const confirmed = window.confirm(
      "Are you sure you want to delete this book?",
    );
    if (!confirmed) {
      return;
    }

    try {
      await api.delete(`/books/${id}/`);
      navigate("/books");
    } catch {
      console.log(err);
      alert("Failed to delete book.");
    }
  };

  const submitReview = async (event) => {
    event.preventDefault();
    try {
      const payload = { book: Number(id), rating: Number(rating), comment };
      const response = myReview
        ? await api.patch(`/reviews/${myReview.id}/`, payload)
        : await api.post("/reviews/", payload);
      setReviews((items) => myReview ? items.map((item) => item.id === myReview.id ? response.data : item) : [...items, response.data]);
      setMyReview(response.data);
    } catch {
      alert("Could not save your review.");
    }
  };

  const deleteReview = async () => {
    try {
      await api.delete(`/reviews/${myReview.id}/`);
      setReviews((items) => items.filter((item) => item.id !== myReview.id));
      setMyReview(null);
      setRating("5");
      setComment("");
    } catch {
      alert("Could not delete your review.");
    }
  };

  if (loadFailure?.id === id) return <p role="alert">{loadFailure.message} <Link to="/books">Back to the catalog</Link></p>;
  if (!book || String(book.id) !== id) return <p role="status">Loading book…</p>;

  const isStaff = currentUser?.is_staff;
  const hasResource = book.pdf_file || book.epub_file || book.audio_file;

  return (
    <div className="book-detail">
      <Link to="/books">Back to the catalog</Link>
      <header className="book-detail-header">
        <BookCover book={book} className="cover-image" />
        <div>
          {book.public_domain && <p className="record-label">Public domain</p>}
          <h1>{book.title}</h1>
          <p className="byline">By <Link to={`/authors/${book.author}`}>{book.author_name}</Link></p>
          {book.description && <p className="book-description">{book.description}</p>}
          <dl className="detail-meta">
            {book.edition_name && <div><dt>Edition</dt><dd>{book.edition_name}</dd></div>}
            {book.cover_credit && <div><dt>Cover source</dt><dd>{book.cover_credit}</dd></div>}
            {book.work && <div><dt>Work</dt><dd><Link to={`/works/${book.work}`}>See other editions</Link></dd></div>}
            {book.language && <div><dt>Language</dt><dd>{book.language}</dd></div>}
            {book.publication_year && <div><dt>Published</dt><dd>{book.publication_year}</dd></div>}
            {book.isbn && <div><dt>ISBN</dt><dd>{book.isbn}</dd></div>}
            {book.categories.length > 0 && <div><dt>Subjects</dt><dd>{book.categories.map((category, index) => <span key={category}>
              {index > 0 && " / "}<Link to={`/books?categories=${category}`}>{book.category_names[index]}</Link>
            </span>)}</dd></div>}
            <div><dt>Reader rating</dt><dd>{book.average_rating ? `${book.average_rating} / 5` : "No ratings yet"}</dd></div>
          </dl>
          <div className="book-actions">
            {hasResource && (book.public_domain || isStaff) && <Link className="button-link" to={`/books/${id}/read`}>Read online</Link>}
            {book.source_url && <a className="button-link" href={book.source_url} target="_blank" rel="noreferrer">View source edition</a>}
            {isLoggedIn && <button type="button" aria-pressed={Boolean(favourite)} onClick={toggleFavourite}>{favourite ? "Remove from My Library" : "Save to My Library"}</button>}
            {isStaff && <><Link to={`/books/${id}/edit`}>Edit book</Link><button type="button" className="text-button" onClick={handleDelete}>Delete book</button></>}
          </div>
          {book.public_domain && hasResource && <div className="download-links" aria-label="Downloads">
            {[[book.pdf_file, "Download PDF"], [book.epub_file, "Download EPUB"], [book.audio_file, "Download audio"]].map(([url, label]) =>
              url && <a key={label} href={url} download>{label}</a>)}
          </div>}
        </div>
      </header>
      <BookTools key={book.id} book={book} />
      {related.length > 0 && <section className="recent-strip"><h2>Related books</h2>
        <ul className="plain-book-list">{related.map((item) => <li key={item.id}>
          <Link to={`/books/${item.id}`}>{item.title}</Link>
          <span>{item.author === book.author ? "Same author" : "Shared subject"}</span>
        </li>)}</ul>
      </section>}
      <section className="reviews">
        <h2>Reader reviews</h2>
        {reviews.length === 0 && <p>No reviews yet.</p>}
        {reviews.map((review) => <article key={review.id} className="review"><strong>{review.username}</strong><p>{review.rating} / 5</p><p>{review.comment}</p></article>)}
        {isLoggedIn && <form onSubmit={submitReview} className="review-form">
          <h3>{myReview ? "Edit your review" : "Add a review"}</h3>
          <label>Rating<select value={rating} onChange={(event) => setRating(event.target.value)}>{[1, 2, 3, 4, 5].map((value) => <option key={value} value={value}>{value}</option>)}</select></label>
          <label>Comment<textarea value={comment} onChange={(event) => setComment(event.target.value)} required /></label>
          <button type="submit">{myReview ? "Update review" : "Post review"}</button>
          {myReview && <button type="button" onClick={deleteReview}>Delete review</button>}
        </form>}
      </section>
    </div>
  );
}

export default BookDetail;
