import { useState, useEffect } from "react";
import { useNavigate, useParams } from "react-router-dom";
import api, { getAllPages } from "./api";
import EditionFields, { editionPayload } from "./EditionFields";

function EditBook() {
  const { id } = useParams();
  const [title, setTitle] = useState("");
  const [edition, setEdition] = useState({ work: "", edition_name: "", source_url: "", cover_credit: "", isbn: "", language: "English", publication_year: "" });
  const [author, setAuthor] = useState("");
  const [coverImage, setCoverImage] = useState(null);
  const [pdfFile, setPdfFile] = useState(null);
  const [publicDomain, setPublicDomain] = useState(false);
  const [categories, setCategories] = useState([]);
  const [selectedCategories, setSelectedCategories] = useState([]);
  const [error, setError] = useState("");
  const [loadedId, setLoadedId] = useState(null);
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;
    Promise.all([api.get(`/books/${id}/`), getAllPages("/categories/")])
      .then(([{ data: book }, availableCategories]) => {
        if (!active) return;
        setTitle(book.title);
        setAuthor(book.author);
        setPublicDomain(book.public_domain);
        setEdition({ work: book.work || "", edition_name: book.edition_name, source_url: book.source_url,
          cover_credit: book.cover_credit, isbn: book.isbn, language: book.language, publication_year: book.publication_year || "" });
        setSelectedCategories(book.categories);
        setCategories(availableCategories);
        setCoverImage(null);
        setPdfFile(null);
        setError("");
        setLoadedId(id);
      })
      .catch(() => {
        if (active) setError("Failed to load the book or its categories.");
      });
    return () => { active = false; };
  }, [id]);

  const toggleCategory = (categoryId) => {
    if (selectedCategories.includes(categoryId)) {
      setSelectedCategories(
        selectedCategories.filter((selectedId) => selectedId !== categoryId),
      );
    } else {
      setSelectedCategories([...selectedCategories, categoryId]);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    const formData = new FormData();
    formData.append("title", title);
    formData.append("author", author);
    formData.append("public_domain", String(publicDomain));
    Object.entries(editionPayload(edition)).forEach(([key, value]) => formData.append(key, value ?? ""));
    if (coverImage) {
      formData.append("cover_image", coverImage);
    }
    if (pdfFile) {
      formData.append("pdf_file", pdfFile);
    }
    selectedCategories.forEach((categoryId) => {
      formData.append("categories", categoryId);
    });

    try {
      const data = coverImage || pdfFile
        ? formData
        : { ...editionPayload(edition), title, author, public_domain: publicDomain, categories: selectedCategories };
      await api.patch(`/books/${id}/`, data);
      navigate(`/books/${id}`);
    } catch (err) {
      const errors = Object.values(err.response?.data || {}).flat().join(" ");
      setError(errors || "Failed to update book. Check all fields and try again.");
    }
  };

  if (loadedId !== id) return <p role="status">{error || "Loading book for editing…"}</p>;

  return (
    <form onSubmit={handleSubmit}>
      <h2>Edit Book</h2>
      {error && <p style={{ color: "red" }}>{error}</p>}
      <input
        type="text"
        placeholder="Title"
        value={title}
        onChange={(e) => setTitle(e.target.value)}
      />
      <input
        type="text"
        placeholder="Author ID"
        value={author}
        onChange={(e) => { setAuthor(e.target.value); setEdition({ ...edition, work: "" }); }}
      />
      <label>Cover Image</label>
      <input type="file" onChange={(e) => setCoverImage(e.target.files[0])} />
      <label>PDF File</label>
      <input type="file" onChange={(e) => setPdfFile(e.target.files[0])} />
      <label>
        <input type="checkbox" checked={publicDomain} onChange={(event) => setPublicDomain(event.target.checked)} />
        Public-domain files (available to everyone)
      </label>
      <EditionFields author={author} edition={edition} setEdition={setEdition} />
      <div className="category-picker">
        <p>Categories:</p>
        {categories.map((category) => (
          <label key={category.id}>
            <input
              type="checkbox"
              checked={selectedCategories.includes(category.id)}
              onChange={() => toggleCategory(category.id)}
            />
            {category.name}
          </label>
        ))}
      </div>
      <button type="submit">Save Changes</button>
    </form>
  );
}

export default EditBook;
