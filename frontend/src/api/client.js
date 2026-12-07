import axios from "axios";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

const api = axios.create({
  baseURL: API_URL,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export function setTokens({ access, refresh }) {
  if (access) localStorage.setItem("access_token", access);
  if (refresh) localStorage.setItem("refresh_token", refresh);
}

export function clearTokens() {
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
}

export function getAccessToken() {
  return localStorage.getItem("access_token");
}

export async function signup(email, password) {
  const { data } = await api.post("/api/auth/signup/", { email, password });
  setTokens(data);
  return data;
}

export async function login(email, password) {
  const { data } = await api.post("/api/auth/login/", { email, password });
  setTokens(data);
  return data;
}

export async function fetchMe() {
  const { data } = await api.get("/api/auth/me/");
  return data;
}

export async function getFacebookConnectUrl() {
  const { data } = await api.get("/api/facebook/connect/");
  return data.oauth_url;
}

export async function facebookCallback(code) {
  const { data } = await api.post("/api/facebook/callback/", { code });
  return data;
}

export async function facebookStatus() {
  const { data } = await api.get("/api/facebook/status/");
  return data;
}

export async function facebookRefresh() {
  const { data } = await api.post("/api/facebook/refresh/");
  return data;
}

export async function facebookDisconnect() {
  const { data } = await api.delete("/api/facebook/disconnect/");
  return data;
}

export async function listConversations(params = {}) {
  const { data } = await api.get("/api/conversations/", { params });
  return data;
}

export async function getConversationMessages(conversationId) {
  const { data } = await api.get(`/api/conversations/${conversationId}/messages/`);
  return data;
}

export async function sendMessage(payload) {
  const { data } = await api.post("/api/messages/send/", payload);
  return data;
}

export async function enablePageMessaging(pageId) {
  const { data } = await api.post(`/api/pages/${pageId}/enable-messaging/`);
  return data;
}

export async function enableWabaMessaging(wabaId) {
  const { data } = await api.post(`/api/waba/${wabaId}/enable-messaging/`);
  return data;
}

export async function listKnowledgeDocuments() {
  const { data } = await api.get("/api/knowledge/documents/");
  return data;
}

export async function uploadKnowledgeDocument(file) {
  const form = new FormData();
  form.append("file", file);
  const { data } = await api.post("/api/knowledge/documents/", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function deleteKnowledgeDocument(id) {
  await api.delete(`/api/knowledge/documents/${id}/`);
}

export async function reprocessKnowledgeDocument(id) {
  const { data } = await api.post(`/api/knowledge/documents/${id}/reprocess/`);
  return data;
}

export async function knowledgeChat(message) {
  const { data } = await api.post("/api/knowledge/chat/", { message });
  return data;
}

export async function getTwilioVoiceStatus() {
  const { data } = await api.get("/api/voice/twilio/status/");
  return data;
}

export default api;
