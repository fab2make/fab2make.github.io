// src/App.jsx (请确保是这个版本)

import React, { useRef } from 'react';
import { Routes, Route } from 'react-router-dom';
import Sidebar from './components/Sidebar';
import PaperList from './pages/PaperList';
import PaperDetail from './pages/PaperDetail';
import ProfilePage from './pages/ProfilePage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import CollectionsPage from './pages/CollectionsPage';
import { ScrollContext } from './context/ScrollContext';
import AssistantPage from './pages/AssistantPage';


if (window.history.scrollRestoration) {
  window.history.scrollRestoration = 'manual';
}

function App() {
  const mainScrollRef = useRef(null);

  return (
    <ScrollContext.Provider value={{ scrollableContainerRef: mainScrollRef }}>
      <div className="flex h-screen bg-slate-50">
        <Sidebar />
        <main ref={mainScrollRef} className="flex-1 overflow-y-auto">
          <Routes>
            <Route path="/" element={<PaperList />} />
            <Route path="/papers/:id" element={<PaperDetail />} />
            <Route path="/collections" element={<CollectionsPage />} />
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/assistant" element={<AssistantPage />} />
          </Routes>
        </main>
      </div>
    </ScrollContext.Provider>
  );
}

export default App;