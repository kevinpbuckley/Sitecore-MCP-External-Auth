"""
Agent with Sitecore MCP using MCPStreamableHTTPTool
This is the correct approach using Agent Framework's built-in MCP support
"""
import asyncio
import os
from dotenv import load_dotenv
from agent_framework import ChatAgent, MCPStreamableHTTPTool
from agent_framework.azure import AzureOpenAIChatClient
from mcp_compliant_auth import authenticate_mcp_server

# Load environment variables
load_dotenv()

async def main():
    """Main function to run the agent with MCP tools"""
    
    print("\n" + "="*70)
    print("Sitecore Agent with MCP Tools")
    print("="*70)
    
    # Step 1: Authenticate with Sitecore MCP
    print("\nStep 1: Authenticate with Sitecore MCP")
    print("="*70)
    mcp_url, access_token = await authenticate_mcp_server()
    
    if not access_token:
        print("❌ Failed to authenticate with MCP server")
        return
    
    # Step 2: Configure Azure OpenAI
    print("\nStep 2: Configure Azure OpenAI")
    print("="*70)
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT")
    api_key = os.getenv("AZURE_OPENAI_API_KEY")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2025-01-01-preview")
    
    print(f"✓ Endpoint: {endpoint}")
    print(f"✓ Deployment: {deployment}")
    print(f"✓ API Version: {api_version}")
    
    # Step 3: Create Agent with MCP Tools
    print("\nStep 3: Create Agent with MCP Tools")
    print("="*70)
    
    try:
        async with (
            MCPStreamableHTTPTool(
                name="Sitecore Marketer MCP",
                url=mcp_url,
                headers={
                    "Authorization": f"Bearer {access_token}",
                },
            ) as mcp_server,
            ChatAgent(
                chat_client=AzureOpenAIChatClient(
                    endpoint=endpoint,
                    deployment_name=deployment,
                    api_key=api_key,
                    api_version=api_version
                ),
                name="SitecoreAgent",
                instructions="You are a helpful Sitecore assistant that can manage sites, content, and marketing operations using the available MCP tools.",
            ) as agent,
        ):
            print("✓ Agent created with Sitecore MCP tools")
            
            # Step 4: Chat Loop
            print("\nStep 4: Chat")
            print("="*70)
            print("Agent is ready! Type 'exit' to quit.\n")
            
            while True:
                user_input = input("You: ").strip()
                
                if user_input.lower() in ['exit', 'quit']:
                    print("Goodbye!")
                    break
                
                if not user_input:
                    continue
                
                try:
                    # Run the agent with MCP tools
                    result = await agent.run(
                        user_input,
                        tools=mcp_server
                    )
                    print(f"\nAgent: {result}\n")
                    
                except Exception as e:
                    print(f"\n❌ Error: {e}\n")
                    import traceback
                    traceback.print_exc()
    
    except Exception as e:
        print(f"\n❌ Error setting up agent: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
