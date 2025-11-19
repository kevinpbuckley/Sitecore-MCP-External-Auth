/**
 * API Route: OAuth Callback Handler
 * GET /api/auth/callback
 */

import { NextRequest, NextResponse } from 'next/server';
import { cookies } from 'next/headers';
import {
  discoverOAuthMetadata,
  exchangeCodeForToken,
} from '@/lib/mcp-oauth';

export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
    const code = searchParams.get('code');
    const state = searchParams.get('state');
    const error = searchParams.get('error');

    if (error) {
      return NextResponse.redirect(
        `${process.env.NEXT_PUBLIC_APP_URL}?error=${error}`
      );
    }

    if (!code || !state) {
      return NextResponse.redirect(
        `${process.env.NEXT_PUBLIC_APP_URL}?error=missing_code_or_state`
      );
    }

    // Retrieve stored values from cookies
    const cookieStore = await cookies();
    const storedState = cookieStore.get('oauth_state')?.value;
    const codeVerifier = cookieStore.get('oauth_code_verifier')?.value;
    const clientId = cookieStore.get('oauth_client_id')?.value;

    // Validate state (CSRF protection)
    if (state !== storedState) {
      return NextResponse.redirect(
        `${process.env.NEXT_PUBLIC_APP_URL}?error=state_mismatch`
      );
    }

    if (!codeVerifier || !clientId) {
      return NextResponse.redirect(
        `${process.env.NEXT_PUBLIC_APP_URL}?error=missing_oauth_data`
      );
    }

    const mcpServerUrl =
      process.env.SITECORE_MCP_URL ||
      'https://edge-platform.sitecorecloud.io/mcp/marketer-mcp-prod';
    const redirectUri =
      process.env.OAUTH_REDIRECT_URI ||
      `${process.env.NEXT_PUBLIC_APP_URL}/api/auth/callback`;

    // Discover OAuth endpoints
    const metadata = await discoverOAuthMetadata(mcpServerUrl);

    // Exchange code for token
    const tokenResponse = await exchangeCodeForToken(
      metadata.token_endpoint,
      code,
      redirectUri,
      clientId,
      codeVerifier,
      mcpServerUrl
    );

    // Store tokens in httpOnly cookies
    cookieStore.set('mcp_access_token', tokenResponse.access_token, {
      httpOnly: true,
      secure: process.env.NODE_ENV === 'production',
      sameSite: 'lax',
      maxAge: tokenResponse.expires_in || 86400, // Default 24 hours
      path: '/',
    });

    if (tokenResponse.refresh_token) {
      cookieStore.set('mcp_refresh_token', tokenResponse.refresh_token, {
        httpOnly: true,
        secure: process.env.NODE_ENV === 'production',
        sameSite: 'lax',
        maxAge: 2592000, // 30 days
        path: '/',
      });
    }

    // Clean up temporary OAuth cookies
    cookieStore.delete('oauth_state');
    cookieStore.delete('oauth_code_verifier');
    cookieStore.delete('oauth_client_id');

    // Redirect to chat page
    return NextResponse.redirect(`${process.env.NEXT_PUBLIC_APP_URL}/chat`);
  } catch (error) {
    console.error('OAuth callback error:', error);
    return NextResponse.redirect(
      `${process.env.NEXT_PUBLIC_APP_URL}?error=authentication_failed`
    );
  }
}
