'use client';

import { useState } from 'react';
import axios from 'axios';
import { exportToNotion, checkNotionConnection } from '../utils/notionExport';

const OCRProcessor = ({ files, onProcessingComplete }) => {
  const [processingStatus, setProcessingStatus] = useState('idle');
  const [ocrResults, setOcrResults] = useState([]);
  const [currentFileIndex, setCurrentFileIndex] = useState(0);
  const [showRawText, setShowRawText] = useState(false);
  const [exportStatus, setExportStatus] = useState('idle');
  const [exportResults, setExportResults] = useState(null);

  const processFiles = async () => {
    if (!files || files.length === 0) return;
    
    setProcessingStatus('processing');
    const results = [];
    
    try {
      for (let i = 0; i < files.length; i++) {
        setCurrentFileIndex(i);
        
        try {
          // Process each file with the backend API
          const result = await processFileWithAPI(files[i]);
          results.push(result);
        } catch (error) {
          console.error(`Error processing file ${files[i].original_filename}:`, error);
          // Add error result for failed files
          results.push({
            filename: files[i].original_filename,
            error: error.message,
            has_text: false,
            needsTesseract: error.message.includes('Tesseract OCR not installed')
          });
        }
      }
      
      setOcrResults(results);
      setProcessingStatus('completed');
      onProcessingComplete && onProcessingComplete(results);
      
    } catch (error) {
      console.error('Error processing files:', error);
      setProcessingStatus('error');
    }
  };

  const handleExportToNotion = async () => {
    const successfulResults = ocrResults.filter(result => !result.error);
    
    if (successfulResults.length === 0) {
      alert('No successful OCR results to export');
      return;
    }

    setExportStatus('exporting');
    
    try {
      const results = await exportToNotion(successfulResults);
      setExportResults(results);
      setExportStatus('completed');
      
      if (results.success) {
        alert(`Successfully exported ${results.successfulExports} of ${results.totalFiles} files to Notion!`);
      } else {
        alert(`Export failed: ${results.error}`);
      }
    } catch (error) {
      console.error('Export failed:', error);
      setExportStatus('error');
      alert(`Export failed: ${error.message}`);
    }
  };

  const processFileWithAPI = async (fileMetadata) => {
    // Since we only have file metadata, we need to fetch the actual file
    // This assumes the backend has stored the file and we can access it by file_id
    try {
      const response = await axios.post(`http://localhost:8000/api/convert`, 
        new URLSearchParams({
          'file_id': fileMetadata.file_id
        }), {
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
        },
      });
      
      console.log("Response:", response.data)
      return response.data;
    } catch (error) {
      throw new Error(`Failed to process ${fileMetadata.original_filename}: ${error.message}`);
    }
  };

  if (processingStatus === 'idle') {
    return (
      <div className="ocr-processor">
        <div className="process-section">
          <h3>Ready to Process Files</h3>
          <p>Click below to extract text from your uploaded files using OCR.</p>
          <button 
            onClick={processFiles}
            className="process-button"
          >
            Extract Text from {files.length} file(s)
          </button>
        </div>
      </div>
    );
  }

  if (processingStatus === 'processing') {
    return (
      <div className="ocr-processor">
        <div className="processing-section">
          <div className="loading-spinner"></div>
          <h3>Processing Files...</h3>
          <p>Extracting text from file {currentFileIndex + 1} of {files.length}</p>
          <div className="progress-bar">
            <div 
              className="progress-fill" 
              style={{ width: `${((currentFileIndex + 1) / files.length) * 100}%` }}
            ></div>
          </div>
        </div>
      </div>
    );
  }

  if (processingStatus === 'error') {
    return (
      <div className="ocr-processor error">
        <h3>Processing Error</h3>
        <p>There was an error processing your files. Please try again.</p>
        <button 
          onClick={processFiles}
          className="retry-button"
        >
          Retry Processing
        </button>
      </div>
    );
  }

  if (processingStatus === 'completed') {
    return (
      <div className="ocr-processor completed">
        <h3>Text Extraction Complete!</h3>
        <p>Successfully processed {ocrResults.length} file(s)</p>
        
        <div className="text-toggle">
          <button 
            onClick={() => setShowRawText(!showRawText)}
            className={`toggle-button ${showRawText ? 'active' : ''}`}
          >
            {showRawText ? 'Show Cleaned Text' : 'Show Raw OCR Text'}
          </button>
        </div>

        <div className="results-container">
          {ocrResults.map((result, index) => (
            <div key={index} className="result-item">
              <div className="result-header">
                <h4>{result.filename}</h4>
                <div className="result-stats">
                  <span className="stat">
                    {showRawText ? result.raw_text_length : result.cleaned_text_length} characters
                  </span>
                  {!showRawText && result.cleanup_stats && (
                    <span className="stat cleanup-stat">
                      {result.cleanup_stats.characters_removed} chars cleaned
                    </span>
                  )}
                </div>
              </div>
              
              <div className="text-content">
                <pre className="extracted-text">
                  {showRawText ? result.raw_text : result.cleaned_text}
                </pre>
              </div>
              
              {!showRawText && result.cleanup_stats && (
                <div className="cleanup-summary">
                  <small>
                    Cleanup: {result.cleanup_stats.paragraphs_created} paragraphs, 
                    {result.cleanup_stats.cleaned_lines} lines
                  </small>
                </div>
              )}
            </div>
          ))}
        </div>
        
        <div className="export-section">
          <button 
            className={`export-button ${exportStatus === 'exporting' ? 'exporting' : ''}`}
            onClick={handleExportToNotion}
            disabled={exportStatus === 'exporting'}
          >
            {exportStatus === 'exporting' 
              ? 'Exporting to Notion...' 
              : 'Export All to Notion'
            }
          </button>
          
          {exportStatus === 'completed' && exportResults && (
            <div className="export-results">
              <p className="export-summary">
                ✅ Exported {exportResults.successfulExports} of {exportResults.totalFiles} files successfully
                {exportResults.failedExports > 0 && (
                  <span className="failed-count"> ({exportResults.failedExports} failed)</span>
                )}
              </p>
              
              {exportResults.results && exportResults.results.length > 0 && (
                <div className="export-details">
                  {exportResults.results.map((result, index) => (
                    <div key={index} className={`export-item ${result.success ? 'success' : 'error'}`}>
                      <span className="filename">
                        {result.success ? '✅' : '❌'} {result.filename}
                      </span>
                      {result.success && result.notionUrl && (
                        <a 
                          href={result.notionUrl} 
                          target="_blank" 
                          rel="noopener noreferrer"
                          className="notion-link"
                        >
                          View in Notion
                        </a>
                      )}
                      {!result.success && (
                        <span className="error-message">{result.error}</span>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    );
  }

  return null;
};

export default OCRProcessor;