import React, { StrictMode, Suspense, lazy } from 'react';
import { createRoot } from 'react-dom/client';
import './index.css';
import './product.css';
import { AuthProvider } from './contexts/AuthContext';

const App = lazy(() => import('./App.jsx'));

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <AuthProvider>
      <Suspense fallback={<main className="min-h-screen bg-paper text-muted grid place-items-center">Loading your workspace…</main>}>
        <App />
      </Suspense>
    </AuthProvider>
  </StrictMode>,
);
