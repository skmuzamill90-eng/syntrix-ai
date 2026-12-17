import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import Layout from "./components/Layout";

import LoginRegister from "./pages/LoginRegister";
import Dashboard from "./pages/Dashboard";
import DocumentUpload from "./pages/DocumentUpload";
import DocumentManagement from "./pages/DocumentManagement";
import AIAssistant from "./pages/AIAssistant";
import RagKnowledgeBase from "./pages/RagKnowledgeBase";
import DocumentSummarization from "./pages/DocumentSummarization";
import DataExtraction from "./pages/DataExtraction";
import DataValidation from "./pages/DataValidation";
import ConflictDetection from "./pages/ConflictDetection";
import AnalyticsDashboard from "./pages/AnalyticsDashboard";
import WordCloudTopics from "./pages/WordCloudTopics";
import ReportGenerator from "./pages/ReportGenerator";
import OfficialQuery from "./pages/OfficialQuery";
import Notifications from "./pages/Notifications";
import UserManagement from "./pages/UserManagement";

function Protected({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="p-10 text-center text-slate-500">Loading SYNTRIX...</div>;
  if (!user) return <Navigate to="/login" replace />;
  return <Layout>{children}</Layout>;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginRegister />} />
          <Route path="/" element={<Protected><Dashboard /></Protected>} />
          <Route path="/upload" element={<Protected><DocumentUpload /></Protected>} />
          <Route path="/documents" element={<Protected><DocumentManagement /></Protected>} />
          <Route path="/assistant" element={<Protected><AIAssistant /></Protected>} />
          <Route path="/knowledge-base" element={<Protected><RagKnowledgeBase /></Protected>} />
          <Route path="/summarize" element={<Protected><DocumentSummarization /></Protected>} />
          <Route path="/extraction" element={<Protected><DataExtraction /></Protected>} />
          <Route path="/validation" element={<Protected><DataValidation /></Protected>} />
          <Route path="/conflicts" element={<Protected><ConflictDetection /></Protected>} />
          <Route path="/analytics" element={<Protected><AnalyticsDashboard /></Protected>} />
          <Route path="/wordcloud" element={<Protected><WordCloudTopics /></Protected>} />
          <Route path="/reports" element={<Protected><ReportGenerator /></Protected>} />
          <Route path="/official-query" element={<Protected><OfficialQuery /></Protected>} />
          <Route path="/notifications" element={<Protected><Notifications /></Protected>} />
          <Route path="/users" element={<Protected><UserManagement /></Protected>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
