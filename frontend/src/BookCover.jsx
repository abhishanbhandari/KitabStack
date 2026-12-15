export default function BookCover({ book, className, loading }) {
  const sample = book.edition_name === "Kitab Stack demo preview" ||
    (!book.cover_credit && !book.uploaded_by && book.description?.startsWith("A classic public-domain edition of "));
  if (book.cover_image && !sample) return <img src={book.cover_image} alt="" className={className} loading={loading} />;
  return <span className="cover-placeholder" aria-hidden="true">{sample ? "Sample" : "No cover"}</span>;
}
