from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
import httpx
import os
from typing import Optional
import logging
import urllib.parse
import json

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/notion", tags=["notion"])

# Global variable to store access token (in production, use proper session management)
notion_access_token = None

class NotionExportRequest(BaseModel):
    title: str
    content: str
    parent_id: Optional[str] = None

def create_notion_blocks(content: str):
    """
    Split long content into multiple paragraph blocks to comply with Notion's 2000 character limit.
    """
    blocks = []
    max_length = 2000
    
    # Split content into chunks of max_length
    for i in range(0, len(content), max_length):
        chunk = content[i:i + max_length]
        block = {
            "object": "block",
            "type": "paragraph",
            "paragraph": {
                "rich_text": [
                    {
                        "type": "text",
                        "text": {
                            "content": chunk
                        }
                    }
                ]
            }
        }
        blocks.append(block)
    
    return blocks

@router.get("/auth")
async def notion_auth():
    """Redirect to Notion OAuth"""
    client_id = os.getenv("NOTION_CLIENT_ID")
    redirect_uri = "http://localhost:3000/callback"
    
    if not client_id:
        raise HTTPException(status_code=500, detail="Notion client ID not configured")
    
    # Properly encode the redirect URI
    encoded_redirect_uri = urllib.parse.quote(redirect_uri, safe='')
    
    auth_url = f"https://api.notion.com/v1/oauth/authorize?client_id={client_id}&response_type=code&owner=user&redirect_uri={encoded_redirect_uri}"
    return {"auth_url": auth_url}

@router.get("/status")
async def notion_status():
    """Check if Notion is connected"""
    global notion_access_token
    return {
        "connected": notion_access_token is not None,
        "message": "Notion connected" if notion_access_token else "Notion not connected"
    }

@router.post("/callback")
async def notion_callback(request: dict):
    """Handle OAuth callback"""
    global notion_access_token
    
    code = request.get("code")
    if not code:
        raise HTTPException(status_code=400, detail="Authorization code required")
    
    client_id = os.getenv("NOTION_CLIENT_ID")
    client_secret = os.getenv("NOTION_CLIENT_SECRET")
    redirect_uri = "http://localhost:3000/callback"
    
    if not client_id or not client_secret:
        raise HTTPException(status_code=500, detail="Notion credentials not configured")
    
    # Exchange code for access token using proper OAuth format
    import base64
    credentials = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    
    async with httpx.AsyncClient() as client:
        try:
            # Use form data instead of JSON for OAuth token exchange
            form_data = {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri
            }
            
            response = await client.post(
                "https://api.notion.com/v1/oauth/token",
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Authorization": f"Basic {credentials}",
                    "Notion-Version": "2022-06-28"
                },
                data=form_data  # Use data instead of json
            )
            
            logger.info(f"Notion OAuth response status: {response.status_code}")
            logger.info(f"Notion OAuth response: {response.text}")
            
            if response.status_code != 200:
                raise HTTPException(
                    status_code=400, 
                    detail=f"Failed to get access token: {response.text}"
                )
            
            data = response.json()
            notion_access_token = data.get("access_token")
            
            if not notion_access_token:
                raise HTTPException(status_code=400, detail="No access token received")
            
            logger.info("Notion OAuth successful - access token received")
            return {"success": True, "message": "Notion connected successfully"}
            
        except HTTPException as e:
            # Re-raise HTTPException as-is to preserve status codes and details
            logger.error(f"HTTP error: {e.detail}")
            raise e
        except httpx.RequestError as e:
            logger.error(f"Request error: {e}")
            raise HTTPException(status_code=500, detail=f"Request failed: {str(e)}")
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")

@router.post("/export")
async def export_to_notion(request: Request):
    """Export content to Notion"""
    global notion_access_token
    
    # Capture raw request data for debugging
    try:
        raw_body = await request.body()
        content_type = request.headers.get("content-type", "")
        logger.info(f"Raw request body: {raw_body}")
        logger.info(f"Content-Type header: {content_type}")
        logger.info(f"All headers: {dict(request.headers)}")
        
        # Parse JSON manually to see what we're getting
        if raw_body:
            try:
                json_data = json.loads(raw_body)
                logger.info(f"Parsed JSON data: {json_data}")
                logger.info(f"JSON keys: {list(json_data.keys()) if isinstance(json_data, dict) else 'Not a dict'}")
            except json.JSONDecodeError as e:
                logger.error(f"JSON decode error: {e}")
                raise HTTPException(status_code=422, detail=f"Invalid JSON: {str(e)}")
        else:
            logger.error("Empty request body")
            raise HTTPException(status_code=422, detail="Empty request body")
            
        # Validate required fields manually
        if not isinstance(json_data, dict):
            raise HTTPException(status_code=422, detail="Request body must be a JSON object")
            
        title = json_data.get("title")
        content = json_data.get("content")
        parent_id = json_data.get("parent_id")
        
        if not title:
            raise HTTPException(status_code=422, detail="Missing required field: title")
        if not content:
            raise HTTPException(status_code=422, detail="Missing required field: content")
            
        logger.info(f"Validated request: title='{title}', content_length={len(content)}, parent_id='{parent_id}'")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing request: {e}")
        raise HTTPException(status_code=422, detail=f"Request processing error: {str(e)}")
    
    if not notion_access_token:
        raise HTTPException(status_code=401, detail="Notion not connected")
    
    parent_id = parent_id or os.getenv("NOTION_PAGE_ID")
    logger.info(f"Using parent_id: {parent_id}, env NOTION_PAGE_ID: {os.getenv('NOTION_PAGE_ID')}")
    
    if not parent_id:
        # If no parent_id is provided, create as a top-level page in the workspace
        logger.info("No parent_id provided, creating as top-level page in workspace")
        parent_obj = {"type": "workspace", "workspace": True}
    else:
        parent_obj = {"page_id": parent_id}
    
    # Create page in Notion
    try:
        logger.info("Starting Notion API call...")
        logger.info(f"Access token present: {bool(notion_access_token)}")
        logger.info(f"Parent object: {parent_obj}")
        
        async with httpx.AsyncClient() as client:
            logger.info("Making request to Notion API...")
            response = await client.post(
                "https://api.notion.com/v1/pages",
                headers={
                    "Authorization": f"Bearer {notion_access_token}",
                    "Content-Type": "application/json",
                    "Notion-Version": "2022-06-28"
                },
                json={
                    "parent": parent_obj,
                    "properties": {
                        "title": {
                            "title": [
                                {
                                    "text": {
                                    "content": title
                                }
                                }
                            ]
                        }
                    },
                    "children": create_notion_blocks(content)
                }
            )
            logger.info("Notion API request completed")
            
            # Log the full response for debugging
            logger.info(f"Notion API response status: {response.status_code}")
            logger.info(f"Notion API response headers: {dict(response.headers)}")
            logger.info(f"Notion API response body: {response.text}")
            
            if response.status_code != 200:
                # Parse error details from Notion API response
                try:
                    error_details = response.json()
                    logger.error(f"Notion API error details: {error_details}")
                    error_message = error_details.get("message", "Unknown error")
                    error_code = error_details.get("code", "unknown_error")
                    raise HTTPException(
                        status_code=response.status_code, 
                        detail=f"Notion API error ({error_code}): {error_message}"
                    )
                except ValueError:
                    # If response is not JSON, use raw text
                    raise HTTPException(
                        status_code=response.status_code, 
                        detail=f"Failed to create Notion page: {response.text}"
                    )
            
            data = response.json()
            return {
                "success": True,
                "page_id": data.get("id"),
                "page_url": data.get("url"),
                "message": "Successfully exported to Notion"
            }
            
    except Exception as e:
        logger.error(f"Exception during Notion API call: {e}")
        logger.error(f"Exception type: {type(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to call Notion API: {str(e)}")