import re
from flask import Blueprint, request, jsonify
from geheimsprache import encode, decode

geheimsprache_bp = Blueprint('geheimsprache', __name__, url_prefix='/api/geheimsprache')

@geheimsprache_bp.post('/convert')
def convert():
    if request.content_length is None or request.content_length > 16384:
        return jsonify(error='Invalid request size.'), 413
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error='Invalid request.'), 400
    action, message, key = data.get('action'), data.get('message'), data.get('key','')
    if not isinstance(message,str) or not isinstance(key,str) or len(key)>128:
        return jsonify(error='Invalid input or key.'), 400
    try:
        if action=='encode' and len(message)<=300:
            result=encode(message,key)
        elif action=='decode' and len(message)<=1600 and re.fullmatch(r'[0-9]{1,2}(?:\.[0-9]+)?%?',message.strip()):
            result=decode(message,key,max_chars=300)
        else:
            raise ValueError('Invalid action, percentage or input length.')
        response=jsonify(result=result)
        response.headers['Cache-Control']='no-store'
        return response
    except (ValueError, ZeroDivisionError) as e:
        return jsonify(error=str(e)),400
