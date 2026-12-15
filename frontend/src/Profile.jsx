import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "./api";

export default function Profile({ publicUsername }) {
  const [profile, setProfile] = useState(null);
  const [draft, setDraft] = useState(null);
  const [avatar, setAvatar] = useState(null);
  const [avatarVersion, setAvatarVersion] = useState(0);
  const [avatarView, setAvatarView] = useState(null);
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const url = publicUsername ? `/readers/${encodeURIComponent(publicUsername)}/` : "/public-profile/";
    api.get(url, { signal: controller.signal }).then(({ data }) => setProfile(data)).catch(() => {
      if (!controller.signal.aborted) setMessage("This profile could not be loaded.");
    });
    return () => controller.abort();
  }, [publicUsername]);

  useEffect(() => {
    if (!profile?.avatar) return;
    const controller = new AbortController();
    const url = new URL(profile.avatar, window.location.origin);
    let objectUrl;
    api.get(url.pathname.slice(4), { responseType: "blob", signal: controller.signal })
      .then(({ data }) => {
        if (!controller.signal.aborted) {
          objectUrl = URL.createObjectURL(data);
          setAvatarView({ url: profile.avatar, objectUrl });
        }
      }).catch(() => {});
    return () => { controller.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [profile?.avatar, avatarVersion]);

  function field(name) {
    return { value: draft[name], onChange: (event) => setDraft({ ...draft, [name]: event.target.value }) };
  }

  async function save(event) {
    event.preventDefault();
    setSaving(true);
    setMessage("");
    const data = new FormData();
    ["display_name", "bio", "preferred_language", "is_public"].forEach((name) => data.append(name, draft[name]));
    if (avatar) data.append("avatar", avatar);
    try {
      const response = await api.patch("/public-profile/", data);
      setProfile(response.data);
      if (avatar) setAvatarVersion((version) => version + 1);
      setAvatar(null);
      setDraft(null);
      setMessage("Profile saved.");
    } catch {
      setMessage("Could not save the profile. Check the fields and use a JPEG, PNG, or WebP under 5 MiB.");
    } finally {
      setSaving(false);
    }
  }

  if (!profile) return <p role="status">{message || "Loading profile…"}</p>;
  const name = profile.display_name || profile.username;
  const initials = name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
  const identity = <header className="profile-header">
    {avatarView && avatarView.url === profile.avatar ? <img alt="" src={avatarView.objectUrl} /> : <span aria-hidden="true">{initials}</span>}
    <div><h1>{name}</h1><p>@{profile.username}</p></div>
  </header>;

  if (publicUsername) return <section className="platform-page reader-profile">
    {identity}
    <div className="workspace-section">
      <h2>About</h2>
      <p>{profile.bio || "No bio provided."}</p>
      {profile.preferred_language && <p>Preferred language: {profile.preferred_language}</p>}
    </div>
  </section>;

  return <section className="platform-page reader-profile">
    <p className="page-context">Your profile</p>
    <div className="workspace-heading">
      {identity}
      {!draft && <button type="button" className="secondary-button" onClick={() => { setDraft({ ...profile }); setMessage(""); }}>Edit profile</button>}
    </div>
    {!draft && message && <p role="status">{message}</p>}
    {!draft ? <div className="workspace-split">
      <section className="workspace-section">
        <h2>Profile details</h2>
        <dl className="profile-record">
          <div><dt>Display name</dt><dd>{profile.display_name || "Not set"}</dd></div>
          <div><dt>Preferred language</dt><dd>{profile.preferred_language || "Not set"}</dd></div>
          <div><dt>Bio</dt><dd className="profile-bio">{profile.bio || "No bio provided."}</dd></div>
        </dl>
      </section>
      <aside className="workspace-section">
        <h2>Visibility</h2>
        <p><strong>{profile.is_public ? "Public profile" : "Private profile"}</strong></p>
        <p>{profile.is_public ? "Anyone with the link can view your profile." : "Only you can view your profile."}</p>
        <p>Reading progress and personal shelves are private. Lists have their own sharing controls.</p>
        {profile.is_public && <Link to={`/readers/${encodeURIComponent(profile.username)}`}>View public profile</Link>}
      </aside>
    </div> : <form className="profile-editor" onSubmit={save}>
      <div className="workspace-split">
        <section className="workspace-section">
          <h2>Profile details</h2>
          <div className="profile-fields">
            <label>Display name<input maxLength={100} {...field("display_name")} autoFocus /></label>
            <label>Preferred language<input maxLength={50} {...field("preferred_language")} /></label>
            <label>Bio<textarea {...field("bio")} rows={4} /></label>
            <label>Profile photo<input type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => setAvatar(event.target.files[0])} /></label>
          </div>
        </section>
        <section className="workspace-section">
          <h2>Visibility</h2>
          <label className="profile-visibility">
            <input type="checkbox" checked={draft.is_public} onChange={(event) => setDraft({ ...draft, is_public: event.target.checked })} />
            Share my profile publicly
          </label>
          <p>Reading activity and personal shelves stay private.</p>
        </section>
      </div>
      <div className="workspace-actions">
        <button disabled={saving}>{saving ? "Saving…" : "Save changes"}</button>
        <button type="button" className="secondary-button" disabled={saving} onClick={() => { setDraft(null); setAvatar(null); setMessage(""); }}>Cancel</button>
        {message && <p role="status">{message}</p>}
      </div>
    </form>}
  </section>;
}
