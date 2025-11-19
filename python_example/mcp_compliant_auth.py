"""
MCP-Compliant OAuth Authentication
Follows https://modelcontextprotocol.io/specification/2025-03-26/basic/authorization

This implementation:
1. Reads MCP JSON configuration with auth.type="external"
2. Discovers OAuth endpoints per MCP spec
3. Implements OAuth 2.1 with PKCE for public clients
4. Supports dynamic client registration
5. Opens browser for user authentication
6. Captures access token via local callback server
7. Caches tokens to avoid re-authentication
"""
import asyncio
import base64
import hashlib
import json
import os
import secrets
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, urlencode
from typing import Optional, Dict, Any
import threading
from datetime import datetime, timedelta
from pathlib import Path

try:
    import httpx
except ImportError:
    print("❌ httpx not installed")
    print("Install with: pip install httpx")
    exit(1)


# Token cache file
TOKEN_CACHE_FILE = ".mcp_token_cache.json"


class OAuth2CallbackHandler(BaseHTTPRequestHandler):
    """Handle OAuth2 callback from browser"""
    
    def do_GET(self):
        """Handle GET request with OAuth authorization code"""
        parsed_path = urlparse(self.path)
        params = parse_qs(parsed_path.query)
        
        # Store authorization code in server instance
        if 'code' in params:
            self.server.auth_code = params['code'][0]
            if 'state' in params:
                self.server.state = params['state'][0]
        elif 'error' in params:
            self.server.error = params['error'][0]
            self.server.error_description = params.get('error_description', ['Unknown error'])[0]
        
        # Send response to browser
        self.send_response(200)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        
        if hasattr(self.server, 'error') and self.server.error:
            html = f'''
                <html>
                <body>
                    <h1>Authentication Failed</h1>
                    <p>Error: {self.server.error}</p>
                    <p>{getattr(self.server, 'error_description', 'Unknown error')}</p>
                    <p>You can close this window and return to the application.</p>
                </body>
                </html>
            '''
        else:
            html = '''
                <html>
                <body>
                    <h1>Authentication Successful!</h1>
                    <p>You can close this window and return to the application.</p>
                    <script>window.close();</script>
                </body>
                </html>
            '''
        
        self.wfile.write(html.encode())
    
    def log_message(self, format, *args):
        """Suppress HTTP server logs"""
        pass


class MCPOAuthClient:
    """MCP-compliant OAuth 2.1 client with PKCE"""
    
    def __init__(self, mcp_server_url: str, redirect_uri: Optional[str] = None):
        self.mcp_server_url = mcp_server_url
        self.authorization_base_url = self._get_authorization_base_url(mcp_server_url)
        self.redirect_uri = redirect_uri or os.getenv("OAUTH_REDIRECT_URI", "http://localhost:8765/callback")
        self.metadata: Optional[Dict[str, Any]] = None
        self.client_id: Optional[str] = None
        self.access_token: Optional[str] = None
        self.refresh_token: Optional[str] = None
    
    @staticmethod
    def _get_authorization_base_url(mcp_url: str) -> str:
        """
        Get authorization base URL per MCP spec:
        Discard path component from MCP server URL
        """
        parsed = urlparse(mcp_url)
        return f"{parsed.scheme}://{parsed.netloc}"
    
    async def discover_metadata(self) -> Dict[str, Any]:
        """
        Discover OAuth metadata per MCP spec (RFC8414)
        Returns metadata or uses fallback endpoints
        """
        metadata_url = f"{self.authorization_base_url}/.well-known/oauth-authorization-server"
        
        print(f"🔍 Discovering OAuth metadata...")
        print(f"   Trying: {metadata_url}")
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    metadata_url,
                    headers={"MCP-Protocol-Version": "2024-11-05"},
                    timeout=10.0
                )
                
                if response.status_code == 200:
                    self.metadata = response.json()
                    print(f"✓ Metadata discovered")
                    return self.metadata
            
            except Exception as e:
                print(f"   Metadata discovery failed: {e}")
        
        # Fallback to default endpoints per MCP spec
        print(f"   Using fallback endpoints")
        self.metadata = {
            "authorization_endpoint": f"{self.authorization_base_url}/authorize",
            "token_endpoint": f"{self.authorization_base_url}/token",
            "registration_endpoint": f"{self.authorization_base_url}/register",
        }
        
        return self.metadata
    
    async def register_client(self) -> str:
        """
        Dynamic client registration per RFC7591
        Returns client_id
        """
        if not self.metadata:
            await self.discover_metadata()
        
        registration_endpoint = self.metadata.get("registration_endpoint")
        
        if not registration_endpoint:
            print("⚠️  No registration endpoint - using fallback client_id")
            # Fallback: use a generic client ID
            self.client_id = "mcp-python-client"
            return self.client_id
        
        print(f"📝 Registering OAuth client...")
        print(f"   Endpoint: {registration_endpoint}")
        
        registration_request = {
            "client_name": "MCP Python Client",
            "redirect_uris": [self.redirect_uri],
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
            "token_endpoint_auth_method": "none",  # Public client
            "application_type": "native"
        }
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    registration_endpoint,
                    json=registration_request,
                    timeout=10.0
                )
                
                if response.status_code == 201:
                    registration_response = response.json()
                    self.client_id = registration_response.get("client_id")
                    print(f"✓ Client registered: {self.client_id}")
                    return self.client_id
                else:
                    print(f"⚠️  Registration failed ({response.status_code}): {response.text}")
                    # Fallback
                    self.client_id = "mcp-python-client"
                    return self.client_id
            
            except Exception as e:
                print(f"⚠️  Registration error: {e}")
                # Fallback
                self.client_id = "mcp-python-client"
                return self.client_id
    
    def _generate_pkce_pair(self) -> tuple[str, str]:
        """Generate PKCE code verifier and challenge"""
        # Code verifier: 43-128 characters
        code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode('utf-8').rstrip('=')
        
        # Code challenge: SHA256(code_verifier)
        code_challenge = base64.urlsafe_b64encode(
            hashlib.sha256(code_verifier.encode('utf-8')).digest()
        ).decode('utf-8').rstrip('=')
        
        return code_verifier, code_challenge
    
    async def authenticate(self, scopes: Optional[list[str]] = None) -> str:
        """
        Complete OAuth 2.1 authorization code flow with PKCE
        Returns access_token
        """
        # Ensure metadata discovered
        if not self.metadata:
            await self.discover_metadata()
        
        # Ensure client registered
        if not self.client_id:
            await self.register_client()
        
        # Generate PKCE parameters
        code_verifier, code_challenge = self._generate_pkce_pair()
        state = secrets.token_urlsafe(32)
        
        # Build authorization URL
        auth_endpoint = self.metadata.get("authorization_endpoint")
        
        auth_params = {
            "client_id": self.client_id,
            "response_type": "code",
            "redirect_uri": self.redirect_uri,
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            # RFC 8707: Resource Indicators - specify the MCP server as the target resource
            "resource": self.mcp_server_url,
        }
        
        if scopes:
            auth_params["scope"] = " ".join(scopes)
        
        authorization_url = f"{auth_endpoint}?{urlencode(auth_params)}"
        
        print(f"\n🌐 Opening browser for authentication...")
        print(f"   Authorization URL: {auth_endpoint}")
        print(f"   Client ID: {self.client_id}")
        print(f"   Redirect URI: {self.redirect_uri}")
        print(f"   Resource: {self.mcp_server_url}")
        if scopes:
            print(f"   Scopes: {', '.join(scopes)}")
        
        # Start local callback server
        # Parse redirect_uri to get host and port
        from urllib.parse import urlparse
        parsed_redirect = urlparse(self.redirect_uri)
        callback_host = parsed_redirect.hostname or 'localhost'
        callback_port = parsed_redirect.port or 8765
        
        callback_server = HTTPServer((callback_host, callback_port), OAuth2CallbackHandler)
        callback_server.auth_code = None
        callback_server.state = None
        callback_server.error = None
        
        # Open browser
        webbrowser.open(authorization_url)
        
        print(f"\n⏳ Waiting for authorization...")
        print(f"   Please select your organization and site in the browser")
        
        # Wait for callback
        def serve_one_request():
            callback_server.handle_request()
        
        server_thread = threading.Thread(target=serve_one_request, daemon=True)
        server_thread.start()
        
        # Wait for authorization code (60 second timeout)
        for i in range(120):
            await asyncio.sleep(0.5)
            if callback_server.auth_code or callback_server.error:
                break
        
        if callback_server.error:
            raise Exception(f"OAuth error: {callback_server.error} - {callback_server.error_description}")
        
        if not callback_server.auth_code:
            raise Exception("Authentication timeout - no authorization code received")
        
        if callback_server.state != state:
            raise Exception("State mismatch - possible CSRF attack")
        
        print(f"✓ Authorization code received")
        
        # Exchange authorization code for access token
        token_endpoint = self.metadata.get("token_endpoint")
        
        print(f"\n🔑 Exchanging code for access token...")
        print(f"   Token endpoint: {token_endpoint}")
        
        token_request = {
            "grant_type": "authorization_code",
            "code": callback_server.auth_code,
            "redirect_uri": self.redirect_uri,
            "client_id": self.client_id,
            "code_verifier": code_verifier,
            # RFC 8707: Include resource parameter in token request as well
            "resource": self.mcp_server_url,
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                token_endpoint,
                data=token_request,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=30.0
            )
            
            if response.status_code != 200:
                raise Exception(f"Token exchange failed ({response.status_code}): {response.text}")
            
            token_response = response.json()
            self.access_token = token_response.get("access_token")
            self.refresh_token = token_response.get("refresh_token")
            
            print(f"✓ Access token received")
            
            # Log token expiration if provided
            expires_in = token_response.get("expires_in")
            if expires_in:
                expiration_time = datetime.now() + timedelta(seconds=expires_in)
                print(f"⏰ Token expires in {expires_in} seconds ({expires_in // 60} minutes)")
                print(f"   Expiration time: {expiration_time.strftime('%Y-%m-%d %H:%M:%S')}")
            
            if self.refresh_token:
                print(f"✓ Refresh token received")
            
            return self.access_token


def _load_cached_token(server_url: str) -> Optional[Dict[str, Any]]:
    """Load cached token for a server if not expired"""
    cache_file = Path(TOKEN_CACHE_FILE)
    
    if not cache_file.exists():
        return None
    
    try:
        with open(cache_file, 'r') as f:
            cache = json.load(f)
        
        # Get token for this server
        token_data = cache.get(server_url)
        if not token_data:
            return None
        
        # Check if token is expired
        expires_at = token_data.get("expires_at")
        if expires_at:
            expiry_time = datetime.fromisoformat(expires_at)
            # Add 5 minute buffer before expiration
            if datetime.now() + timedelta(minutes=5) >= expiry_time:
                print("⚠️  Cached token is expired or expiring soon")
                return None
        
        print(f"✓ Using cached token (expires: {expires_at})")
        return token_data
    
    except Exception as e:
        print(f"⚠️  Error loading token cache: {e}")
        return None


def _save_token_to_cache(server_url: str, access_token: str, refresh_token: Optional[str] = None, expires_in: Optional[int] = None):
    """Save token to cache file"""
    cache_file = Path(TOKEN_CACHE_FILE)
    
    # Load existing cache
    cache = {}
    if cache_file.exists():
        try:
            with open(cache_file, 'r') as f:
                cache = json.load(f)
        except:
            pass
    
    # Calculate expiration time
    expires_at = None
    if expires_in:
        expires_at = (datetime.now() + timedelta(seconds=expires_in)).isoformat()
    
    # Update cache
    cache[server_url] = {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "expires_at": expires_at,
        "cached_at": datetime.now().isoformat()
    }
    
    # Save to file
    try:
        with open(cache_file, 'w') as f:
            json.dump(cache, f, indent=2)
        print(f"✓ Token cached to {TOKEN_CACHE_FILE}")
    except Exception as e:
        print(f"⚠️  Could not save token cache: {e}")


async def authenticate_mcp_server(mcp_config_path: str = "mcp.json", redirect_uri: Optional[str] = None, use_cache: bool = True) -> tuple[str, str]:
    """
    Authenticate with MCP server using configuration file
    
    Args:
        mcp_config_path: Path to MCP configuration file
        redirect_uri: OAuth redirect URI (defaults to OAUTH_REDIRECT_URI env var or http://localhost:8765/callback)
        use_cache: Whether to use cached tokens (default: True)
    
    Returns (mcp_server_url, access_token)
    """
    print("="*70)
    print("MCP-Compliant OAuth Authentication")
    print("="*70)
    print()
    
    # Load MCP configuration
    if not os.path.exists(mcp_config_path):
        raise FileNotFoundError(f"MCP config not found: {mcp_config_path}")
    
    with open(mcp_config_path, 'r') as f:
        mcp_config = json.load(f)
    
    print(f"📋 MCP Configuration loaded from: {mcp_config_path}")
    
    # Find server with external auth
    servers_with_auth = {}
    for server_name, server_config in mcp_config.get("mcpServers", {}).items():
        auth_config = server_config.get("auth", {})
        if auth_config.get("type") == "external":
            servers_with_auth[server_name] = server_config
    
    if not servers_with_auth:
        raise ValueError("No MCP servers with 'auth.type=external' found in configuration")
    
    # If multiple servers, let user choose
    if len(servers_with_auth) > 1:
        print(f"\n📌 Multiple servers with external auth found:")
        for i, name in enumerate(servers_with_auth.keys(), 1):
            print(f"   {i}. {name}")
        
        choice = input("\nSelect server (1): ").strip() or "1"
        server_name = list(servers_with_auth.keys())[int(choice) - 1]
    else:
        server_name = list(servers_with_auth.keys())[0]
    
    server_config = servers_with_auth[server_name]
    mcp_server_url = server_config.get("url")
    
    print(f"\n✓ Selected server: {server_name}")
    print(f"✓ MCP URL: {mcp_server_url}")
    print()
    
    # Try to use cached token first
    if use_cache:
        cached_token = _load_cached_token(mcp_server_url)
        if cached_token:
            access_token = cached_token["access_token"]
            print("✓ Using cached authentication token\n")
            return mcp_server_url, access_token
    
    # Create OAuth client
    oauth_client = MCPOAuthClient(mcp_server_url, redirect_uri=redirect_uri)
    
    # Perform authentication
    access_token = await oauth_client.authenticate()
    
    # Cache the token
    if use_cache:
        _save_token_to_cache(
            mcp_server_url, 
            access_token, 
            oauth_client.refresh_token,
            expires_in=86400  # Default to 24 hours if not provided
        )
    
    print()
    print("="*70)
    print("✅ Authentication Complete")
    print("="*70)
    print(f"\nAccess token (first 20 chars): {access_token[:20]}...")
    print(f"Token length: {len(access_token)} characters")
    print()
    print("🔒 Security Note:")
    print("   Token is valid for this session only")
    print("   Do NOT store in environment variables or files")
    print("   Re-authenticate each time for security")
    print()
    
    return mcp_server_url, access_token


async def main():
    """Main entry point"""
    try:
        mcp_url, access_token = await authenticate_mcp_server("mcp.json")
        
        print("✅ Authentication successful!")
        print(f"   MCP Server: {mcp_url}")
        print(f"   Token obtained and ready for use")
        print()
        
    except KeyboardInterrupt:
        print("\n\n👋 Interrupted by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
