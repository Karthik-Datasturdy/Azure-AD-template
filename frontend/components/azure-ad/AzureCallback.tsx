'use client';
// @ts-nocheck
import React, { useEffect, useRef, useState } from 'react';
import { exchangeTicket, readCallbackParams } from './azureAd';

/**
 * Body of the page at AZURE_AD_FRONTEND_CALLBACK_URL. Exchanges the ticket, then hands the
 * login response to onSuccess(response, next) — store the token and navigate there.
 */
export default function AzureCallback({ onSuccess, loginPath = '/login' }) {
  const [error, setError] = useState('');
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return; // exchange exactly once (tickets are single-use in intent)
    started.current = true;
    const { ticket, next, error: code, message } = readCallbackParams();
    if (!ticket) {
      setError(message || (code ? `Sign-in failed (${code}).` : 'Nothing to sign in with. Please start again.'));
      return;
    }
    exchangeTicket(ticket)
      .then((res) => onSuccess(res, next || ''))
      .catch((e) => setError(e?.message || 'Sign-in failed. Please try again.'));
  }, []);

  return (
    <div className="azure-ad-callback" role="status">
      {error ? (
        <>
          <p className="azure-ad-callback-error">{error}</p>
          <a className="azure-ad-callback-link" href={loginPath}>Back to sign in</a>
        </>
      ) : (
        <p className="azure-ad-callback-text">Signing you in with Microsoft…</p>
      )}
    </div>
  );
}
