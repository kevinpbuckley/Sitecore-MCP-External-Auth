/**
 * API Route: Initiate OAuth Flow
 * GET /api/auth/signin
 */

import { NextRequest, NextResponse } from 'next/server';
import { cookies } from 'next/headers';
import {
  discoverOAuthMetadata,
  registerOAuthClient,
  generatePKCE,
  generateState,
  buildAuthorizationUrl,
} from '@/lib/mcp-oauth';

export async function GET(request: NextRequest) {
  try {
    const mcpServerUrl =
      process.env.SITECORE_MCP_URL ||
      'https://edge-platform.sitecorecloud.io/mcp/marketer-mcp-prod';
    const redirectUri =
      process.env.OAUTH_REDIRECT_URI ||
      `${process.env.NEXT_PUBLIC_APP_URL}/api/auth/callback`;

    // Discover OAuth endpoints
    const metadata = await discoverOAuthMetadata(mcpServerUrl);

    // Register OAuth client
    const clientId = await registerOAuthClient(metadata, redirectUri);

    // Generate PKCE parameters
    const { verifier, challenge } = generatePKCE();
    const state = generateState();

    // Store PKCE verifier and state in httpOnly cookies for security
    const cookieStore = await cookies();
    cookieStore.set('oauth_state', state, {
      httpOnly: true,
      secure: process.env.NODE_ENV === 'production',
      sameSite: 'lax',
      maxAge: 600, // 10 minutes
      path: '/',
    });
    cookieStore.set('oauth_code_verifier', verifier, {
      httpOnly: true,
      secure: process.env.NODE_ENV === 'production',
      sameSite: 'lax',
      maxAge: 600, // 10 minutes
      path: '/',
    });
    cookieStore.set('oauth_client_id', clientId, {
      httpOnly: true,
      secure: process.env.NODE_ENV === 'production',
      sameSite: 'lax',
      maxAge: 600, // 10 minutes
      path: '/',
    });

    // Build authorization URL
    const authUrl = buildAuthorizationUrl(
      metadata.authorization_endpoint,
      clientId,
      redirectUri,
      state,
      challenge,
      mcpServerUrl
    );

    // Redirect to Sitecore OAuth
    return NextResponse.redirect(authUrl);
  } catch (error) {
    console.error('OAuth initiation error:', error);
    return NextResponse.json(
      { error: 'Failed to initiate OAuth flow' },
      { status: 500 }
    );
  }
}
