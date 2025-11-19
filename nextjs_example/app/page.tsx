'use client';

import { useState } from 'react';

export default function Home() {
  const getErrorMessage = (errorCode: string): string => {
    const messages: Record<string, string> = {
      state_mismatch: 'Security error: Invalid authentication state',
      missing_code_or_state: 'Authentication error: Missing required parameters',
      missing_oauth_data: 'Session error: OAuth data not found',
      authentication_failed: 'Authentication failed. Please try again.',
    };
    return messages[errorCode] || `Authentication error: ${errorCode}`;
  };

  const [error] = useState<string | null>(() => {
    if (typeof window === 'undefined') {
      return null;
    }

    const params = new URLSearchParams(window.location.search);
    const errorParam = params.get('error');
    return errorParam ? getErrorMessage(errorParam) : null;
  });

  const handleSignIn = () => {
    window.location.href = '/api/auth/signin';
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-50 to-indigo-100">
      <div className="max-w-md w-full bg-white rounded-lg shadow-xl p-8">
        <div className="text-center">
          <h1 className="text-3xl font-bold text-gray-900 mb-2">
            Solterra Content Agent
          </h1>
          <p className="text-gray-600 mb-8">
            AI-powered content management with Sitecore
          </p>

          {error && (
            <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg">
              <p className="text-red-800 text-sm">{error}</p>
            </div>
          )}

          <button
            onClick={handleSignIn}
            className="w-full bg-indigo-600 hover:bg-indigo-700 text-white font-semibold py-3 px-6 rounded-lg transition duration-200 shadow-md hover:shadow-lg"
          >
            Sign in with Sitecore
          </button>

          <div className="mt-8 pt-6 border-t border-gray-200">
            <h2 className="text-sm font-semibold text-gray-700 mb-3">
              Features:
            </h2>
            <ul className="text-sm text-gray-600 space-y-2 text-left">
              <li className="flex items-start">
                <span className="text-indigo-600 mr-2">✓</span>
                OAuth 2.1 with PKCE authentication
              </li>
              <li className="flex items-start">
                <span className="text-indigo-600 mr-2">✓</span>
                Sitecore MCP integration
              </li>
              <li className="flex items-start">
                <span className="text-indigo-600 mr-2">✓</span>
                Azure OpenAI powered chat
              </li>
              <li className="flex items-start">
                <span className="text-indigo-600 mr-2">✓</span>
                Secure token management
              </li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
