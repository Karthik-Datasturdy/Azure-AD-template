'use client';
// @ts-nocheck
// Microsoft sends the user back here (AZURE_AD_FRONTEND_CALLBACK_URL = http://localhost:3000/login/azure).
import React from 'react';
import AzureCallback from '@/components/azure-ad/AzureCallback';

export default function AzureLoginCallbackPage() {
  return (
    <div className="azure-ad-page">
      <AzureCallback
        loginPath="/login"
        onSuccess={(res, next) => {
          // ── CHANGE: save the login the same way your password login does ──────────────
          // `res` is what backend azure_sso.py login_response() returns.
          localStorage.setItem('access_token', res.access_token);
          window.location.replace(next || '/');   // where to go after login
        }}
      />
    </div>
  );
}
