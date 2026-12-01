'use client';
// @ts-nocheck
import React, { useEffect, useState } from 'react';
import { azureEnabled, azureLoginUrl } from './azureAd';

/** Renders nothing until the API reports Microsoft sign-in is configured. */
export default function MicrosoftSignInButton({ next = '', divider = true, label = 'Sign in with Microsoft' } = {}) {
  const [enabled, setEnabled] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    azureEnabled().then((on) => { if (alive) setEnabled(on); });
    return () => { alive = false; };
  }, []);

  if (!enabled) return null;
  return (
    <div className="azure-ad-signin">
      {divider && <div className="azure-ad-divider"><span>or</span></div>}
      <button
        type="button"
        className="azure-ad-btn"
        disabled={busy}
        onClick={() => { setBusy(true); window.location.assign(azureLoginUrl(next)); }}
      >
        <MicrosoftLogo />
        <span>{busy ? 'Redirecting…' : label}</span>
      </button>
    </div>
  );
}

// Microsoft's four-square mark; its colors are fixed by Microsoft's brand guidelines.
function MicrosoftLogo() {
  return (
    <svg className="azure-ad-logo" viewBox="0 0 21 21" aria-hidden="true">
      <rect x="1" y="1" width="9" height="9" fill="#F25022" />
      <rect x="11" y="1" width="9" height="9" fill="#7FBA00" />
      <rect x="1" y="11" width="9" height="9" fill="#00A4EF" />
      <rect x="11" y="11" width="9" height="9" fill="#FFB900" />
    </svg>
  );
}
