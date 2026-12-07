import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import ProtectedRoute from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import FacebookCallback from "./pages/FacebookCallback";
import Home from "./pages/Home";
import Login from "./pages/Login";
import Signup from "./pages/Signup";
import KnowledgeBase from "./pages/KnowledgeBase";
import Messages from "./pages/Messages";
import SocialMedia from "./pages/SocialMedia";
import VoiceAgent from "./pages/VoiceAgent";

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter basename={import.meta.env.BASE_URL}>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<Signup />} />
          <Route element={<ProtectedRoute />}>
            <Route element={<Layout />}>
              <Route path="/" element={<Home />} />
              <Route path="/social" element={<SocialMedia />} />
              <Route path="/messages" element={<Messages />} />
              <Route path="/knowledge" element={<KnowledgeBase />} />
              <Route path="/voice" element={<VoiceAgent />} />
              <Route path="/auth/facebook/callback" element={<FacebookCallback />} />
            </Route>
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
