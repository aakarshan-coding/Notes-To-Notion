import axios from 'axios';

const API_BASE_URL = 'http://localhost:8000';

// Check if Notion is connected
export const checkNotionConnection = async () => {
  try {
    const response = await axios.get(`${API_BASE_URL}/api/notion/status`);
    return response.data.connected;
  } catch (error) {
    console.error('Error checking Notion connection:', error);
    return false;
  }
};

// Connect to Notion (OAuth flow)
export const connectToNotion = async () => {
  try {
    // Get auth URL from backend
    const response = await axios.get(`${API_BASE_URL}/api/notion/auth`);
    const { auth_url } = response.data;
    

    console.log('Notion auth URL:', auth_url);
    // Redirect to Notion OAuth
    window.location.href = auth_url;


    
  } catch (error) {
    console.error('Error connecting to Notion:', error);
    throw error;
  }
};

// Handle OAuth callback (call this when user returns from Notion)
export const handleNotionCallback = async (code) => {
  try {
    const response = await axios.post(`${API_BASE_URL}/api/notion/callback`, { code });
    return response.data;
  } catch (error) {
    console.error('Error handling Notion callback:', error);
    throw error;
  }
};

// Export content to Notion
export const exportToNotion = async (ocrResults) => {
  try {
    const results = [];
    let successfulExports = 0;
    let failedExports = 0;
    
    for (const result of ocrResults) {
      try {
        //making a post request to the backend to export the content to notion
        const response = await axios.post(`${API_BASE_URL}/api/notion/export`, {
          title: `OCR Result - ${result.filename}`,
          content: result.cleaned_text,
        });
        
        results.push({
          filename: result.filename,
          success: true,
          notionUrl: response.data.page_url,
          page_url: response.data.page_url,
          message: response.data.message
        });
        successfulExports++;
      } catch (error) {
        console.error(`Export failed for ${result.filename}:`, error);
        results.push({
          filename: result.filename,
          success: false,
          error: error.response?.data?.detail || error.message || 'Unknown error'
        });
        failedExports++;
      }
    }
    
    // Return the expected structure
    return {
      success: successfulExports > 0,
      results: results,
      successfulExports: successfulExports,
      failedExports: failedExports,
      totalFiles: ocrResults.length
    };
  } catch (error) {
    console.error('Error exporting to Notion:', error);
    throw error;
  }
};