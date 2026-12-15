import "./App.css";
import Login from "./Login";
import Register from "./Register";
import { ForgotPassword, ResetPassword } from "./PasswordReset";
import { BrowserRouter, Navigate, Routes, Route, Link } from "react-router-dom";
import Navbar from "../Navbar";
import BookList from "./BookList";
import BookDetail from "./BookDetail";
import AddBook from "./AddBook";
import EditBook from "./EditBook";
import Profile from "./Profile";
import ProtectedRoute from "./ProtectedRoute";
import MyLibrary from "./MyLibrary";
import Reader from "./Reader";
import Dashboard from "./Dashboard";
import Discover, { PublicReader } from "./Discover";
import StaffRoom from "./StaffRoom";

function App() {
  return (
    <BrowserRouter>
      <Navbar />
      <main className="app-container">
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/" element={<BookList />} />
          <Route path="/register" element={<Register />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password" element={<ResetPassword />} />
          <Route path="/books" element={<BookList />} />
          <Route path="/books/:id" element={<BookDetail />} />
          <Route path="/add-book" element={<ProtectedRoute staffOnly><AddBook /></ProtectedRoute>} />
          <Route path="/books/:id/edit" element={<ProtectedRoute staffOnly><EditBook /></ProtectedRoute>} />
          <Route path="/profile" element={<ProtectedRoute><Profile /></ProtectedRoute>} />
          <Route path="/my-library" element={<ProtectedRoute><MyLibrary /></ProtectedRoute>} />
          <Route path="/books/:id/read" element={<Reader />} />
          <Route path="/authors/:id" element={<Discover kind="authors" />} />
          <Route path="/works/:id" element={<Discover kind="works" />} />
          <Route path="/collections" element={<Discover kind="collections" />} />
          <Route path="/collections/:id" element={<Discover kind="collections" />} />
          <Route path="/lists/:id" element={<Discover kind="public-shelves" />} />
          <Route path="/readers/:username" element={<PublicReader />} />
          <Route path="/staff" element={<ProtectedRoute staffOnly><StaffRoom /></ProtectedRoute>} />
          <Route path="/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <footer className="site-footer"><div><strong>Kitab Stack</strong><Link to="/books">Explore the catalog</Link><a href="/api/docs/">API documentation</a></div></footer>
    </BrowserRouter>
  );
}

export default App;
