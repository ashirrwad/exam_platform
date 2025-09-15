from typing import Any, Dict, List, Union
from bson import ObjectId
from datetime import datetime

def serialize_objectid(data: Union[Dict, List, Any]) -> Union[Dict, List, Any]:
    """
    Recursively convert MongoDB ObjectId fields to strings for JSON serialization.
    
    Args:
        data: MongoDB document, list of documents, or any data structure
        
    Returns:
        Data with ObjectId fields converted to strings
    """
    if isinstance(data, dict):
        # Handle dictionary (MongoDB document)
        result = {}
        for key, value in data.items():
            if isinstance(value, ObjectId):
                result[key] = str(value)
            elif isinstance(value, datetime):
                result[key] = value.isoformat()
            elif isinstance(value, (dict, list)):
                result[key] = serialize_objectid(value)
            else:
                result[key] = value
        return result
    
    elif isinstance(data, list):
        # Handle list of documents
        return [serialize_objectid(item) for item in data]
    
    elif isinstance(data, ObjectId):
        # Handle standalone ObjectId
        return str(data)
    
    elif isinstance(data, datetime):
        # Handle standalone datetime
        return data.isoformat()
    
    else:
        # Return as-is for other types
        return data

def clean_mongodb_document(document: Dict[str, Any], remove_id: bool = False) -> Dict[str, Any]:
    """
    Clean MongoDB document for API response.
    
    Args:
        document: MongoDB document
        remove_id: Whether to remove the _id field entirely
        
    Returns:
        Cleaned document ready for JSON serialization
    """
    if not document:
        return document
    
    # Make a copy to avoid modifying original
    cleaned = document.copy()
    
    # Handle _id field
    if '_id' in cleaned:
        if remove_id:
            del cleaned['_id']
        else:
            cleaned['_id'] = str(cleaned['_id'])
    
    # Recursively clean nested objects
    for key, value in cleaned.items():
        if isinstance(value, ObjectId):
            cleaned[key] = str(value)
        elif isinstance(value, datetime):
            cleaned[key] = value.isoformat()
        elif isinstance(value, dict):
            cleaned[key] = clean_mongodb_document(value, remove_id=False)
        elif isinstance(value, list):
            cleaned[key] = [
                clean_mongodb_document(item, remove_id=False) if isinstance(item, dict) 
                else serialize_objectid(item) 
                for item in value
            ]
    
    return cleaned

def prepare_api_response(data: Union[Dict, List], remove_ids: bool = False) -> Union[Dict, List]:
    """
    Prepare data for API response by handling MongoDB-specific serialization.
    
    Args:
        data: Data to prepare (document or list of documents)
        remove_ids: Whether to remove _id fields from documents
        
    Returns:
        Data ready for JSON serialization
    """
    if isinstance(data, list):
        return [
            clean_mongodb_document(item, remove_id=remove_ids) if isinstance(item, dict)
            else serialize_objectid(item)
            for item in data
        ]
    elif isinstance(data, dict):
        return clean_mongodb_document(data, remove_id=remove_ids)
    else:
        return serialize_objectid(data)