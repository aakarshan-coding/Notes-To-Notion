'use client';

import { useEffect, useRef } from 'react';
import { handleNotionCallback } from '../../utils/notionExport';

export default function CallbackPage() {
  const hasProcessed = useRef(false);

  useEffect(() => {
    // Prevent double execution in React Strict Mode
    if (hasProcessed.current) return;
    hasProcessed.current = true;

    const urlParams = new URLSearchParams(window.location.search);
    const code = urlParams.get('code');
    const error = urlParams.get('error');
    
    if (error) {
      console.error('OAuth error:', error);
      alert('OAuth authorization failed: ' + error);
      window.location.href = '/';
      return;
    }
    
    if (code) {
      handleNotionCallback(code)
        .then(() => {
          alert('Successfully connected to Notion!');
          // Add a small delay to ensure the backend has processed the token
          setTimeout(() => {
            window.location.href = '/';
          }, 500);
        })
        .catch(error => {
          console.error('OAuth callback error:', error);
          alert('Failed to connect to Notion: ' + error.message);
          window.location.href = '/';
        });
    } else {
      console.error('No authorization code received');
      alert('No authorization code received');
      window.location.href = '/';
    }
  }, []);

  return (
    <div style={{ 
      display: 'flex', 
      justifyContent: 'center', 
      alignItems: 'center', 
      height: '100vh',
      flexDirection: 'column'
    }}>
      <h2>Processing Notion Authorization...</h2>
      <p>Please wait while we connect your Notion account.</p>
    </div>
  );
}