import os
import io
from PIL import Image
from typing import Optional
import logging
import numpy as np
from google.cloud import vision

logger = logging.getLogger(__name__)

# Set up Google Cloud Vision credentials
credentials_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "creds", "vision-key.json")
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = credentials_path

# Initialize Vision client globally for reuse
vision_client = vision.ImageAnnotatorClient()

def vision_ocr(image: np.ndarray) -> str:
    """
    Perform OCR on image using Google Cloud Vision API.
    
    Args:
        image: Input image as numpy array
        
    Returns:
        Extracted text as string
    """
    try:
        # Convert numpy array to PIL Image
        if len(image.shape) == 3:
            # RGB image
            pil_image = Image.fromarray(image.astype('uint8'), 'RGB')
        else:
            # Grayscale image - convert to RGB
            pil_image = Image.fromarray(image.astype('uint8'), 'L').convert('RGB')
        
        # Convert PIL image to bytes
        img_byte_arr = io.BytesIO()
        pil_image.save(img_byte_arr, format='PNG')
        img_byte_arr = img_byte_arr.getvalue()
        
        # Create Vision API image object
        vision_image = vision.Image(content=img_byte_arr)
        
        # Call Vision API for document text detection
        response = vision_client.document_text_detection(image=vision_image)
        
        # Check for errors
        if response.error.message:
            raise Exception(f"Vision API error: {response.error.message}")
        
        # Extract text
        annotations = response.full_text_annotation
        if annotations and annotations.text:
            return annotations.text.strip()
        else:
            return ""
            
    except Exception as e:
        logger.error(f"Vision OCR processing failed: {e}")
        raise Exception(f"Vision OCR processing failed: {str(e)}")

class OCRService:
    """Service for performing OCR on images and PDFs"""
    
    @staticmethod
    async def extract_text_from_image(image_path: str) -> Optional[str]:
        """Extract text from an image file using OCR"""
        try:
            # Open the image
            image = Image.open(image_path)
            
            # Convert PIL image to numpy array for processing
            img_array = np.array(image)
            
            # Perform OCR using Google Cloud Vision API
            text = vision_ocr(img_array)
            
            return text
        except Exception as e:
            logger.error(f"Error extracting text from image: {e}")
            raise Exception(f"OCR processing failed: {str(e)}")
    
    @staticmethod
    async def extract_text_from_pdf(pdf_path: str) -> Optional[str]:
        """Extract text from a PDF file using OCR"""
        try:
            # Import pdf2image for PDF to image conversion
            from pdf2image import convert_from_path
            
            # Set poppler path for Windows
            poppler_path = None
            import platform
            if platform.system() == 'Windows':
                # Use the poppler binaries we downloaded
                current_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
                poppler_path = os.path.join(current_dir, 'poppler', 'poppler-25.07.0', 'Library', 'bin')
                if not os.path.exists(poppler_path):
                    logger.warning(f"Poppler not found at {poppler_path}")
                    poppler_path = None
            
            # Convert PDF pages to images
            if poppler_path:
                pages = convert_from_path(pdf_path, poppler_path=poppler_path)
            else:
                pages = convert_from_path(pdf_path)
            
            extracted_text = ""
            for page_num, page in enumerate(pages, 1):
                try:
                    # Convert PIL image to numpy array for processing
                    page_array = np.array(page)
                    
                    # Extract text from page using Google Cloud Vision API
                    page_text = vision_ocr(page_array)
                    
                    if page_text.strip():
                        extracted_text += f"\n--- Page {page_num} ---\n{page_text}\n"
                except Exception as page_error:
                    logger.warning(f"Error processing page {page_num}: {page_error}")
                    continue
            
            print("extracteddddd: ", extracted_text)
            return extracted_text.strip() if extracted_text.strip() else None
            
        except ImportError:
            error_msg = (
                "pdf2image library not found. Installing...\n"
                "Please wait while we install the required dependency."
            )
            logger.error(error_msg)
            # Try to install pdf2image
            try:
                import subprocess
                import sys
                subprocess.check_call([sys.executable, "-m", "pip", "install", "pdf2image"])
                logger.info("pdf2image installed successfully. Please retry the operation.")
                raise Exception("pdf2image was just installed. Please retry your request.")
            except subprocess.CalledProcessError:
                raise Exception("Failed to install pdf2image. Please install manually: pip install pdf2image")
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {e}")
            raise Exception(f"PDF OCR processing failed: {str(e)}")