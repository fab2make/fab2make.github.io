// src/main.jsx

import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
import './index.css'
import { BrowserRouter } from 'react-router-dom' // ScrollRestoration 已被移除
import { AuthProvider } from './context/AuthContext';
import { pdfjs } from 'react-pdf';
import pdfWorker from 'pdfjs-dist/build/pdf.worker.min.mjs?url';

// 在应用启动的最开始，就全局地设置好worker的来源
pdfjs.GlobalWorkerOptions.workerSrc = pdfWorker;


ReactDOM.createRoot(document.getElementById('root')).render(
  // <React.StrictMode>
    <BrowserRouter basename={import.meta.env.BASE_URL}>
      {/* <ScrollRestoration /> 已被移除，因为我们的滚动容器是自定义的 <main> 元素,
        而不是整个 window。我们将在 App.jsx 中手动实现这个逻辑。
      */}
      <AuthProvider>
        <App />
      </AuthProvider>
    </BrowserRouter>
  // </React.StrictMode>,
)