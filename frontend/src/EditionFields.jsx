import { useEffect, useState } from "react";
import { getAllPages } from "./api";

export default function EditionFields({ author, edition, setEdition }) {
  const [works, setWorks] = useState([]);
  useEffect(() => { getAllPages("/works/").then(setWorks).catch(() => {}); }, []);
  const fields = [["edition_name", "Edition name"], ["source_url", "Source URL", "url"], ["cover_credit", "Cover credit"],
    ["isbn", "ISBN"], ["language", "Language"], ["publication_year", "Publication year", "number"]];
  return <>
    <label>Work<select value={edition.work || ""} onChange={(event) => setEdition({ ...edition, work: event.target.value })}>
      <option value="">Standalone edition</option>
      {works.filter((work) => String(work.author) === String(author)).map((work) => <option key={work.id} value={work.id}>{work.title}</option>)}
    </select></label>
    {fields.map(([name, label, type]) => <label key={name}>{label}<input type={type || "text"} value={edition[name] || ""}
      onChange={(event) => setEdition({ ...edition, [name]: event.target.value })} /></label>)}
  </>;
}

export function editionPayload(edition) {
  return Object.fromEntries(Object.entries(edition).map(([key, value]) =>
    [key, !value && ["work", "publication_year"].includes(key) ? null : value]));
}
