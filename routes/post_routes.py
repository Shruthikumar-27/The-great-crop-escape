from flask import Blueprint, request, jsonify, session
from database.models import db, Post, User, IntercropDiscussionPost, IntercropDiscussionReply
from utils.decorators import login_required

post_bp = Blueprint('posts', __name__)


def serialize_post(post):
    post_data = post.to_dict()
    current_user_id = session.get('user_id')
    can_manage = bool(current_user_id and post.user_id == current_user_id)
    post_data['can_edit'] = can_manage
    post_data['can_delete'] = can_manage
    post_data['updated_at'] = post.updated_at.isoformat() if post.updated_at else None
    return post_data

# ============================================
# CREATE POST ROUTE
# ============================================

@post_bp.route('/api/create-post', methods=['POST'])
@login_required
def create_post():
    """Create a new post (adviser only)"""
    
    try:
        user = User.query.get(session['user_id'])
        
        if user.role != 'adviser':
            return jsonify({'error': 'Only advisers can create posts'}), 403
        
        data = request.get_json()
        
        # Validate required fields
        if not data.get('content'):
            return jsonify({'error': 'Content is required'}), 400
        
        # Create post
        post = Post(
            user_id=session['user_id'],
            title=data.get('title', 'Update'),
            content=data['content'],
            category=data.get('category', 'news')
        )
        
        db.session.add(post)
        db.session.commit()
        
        return jsonify({
            'message': 'Post created successfully',
            'post': serialize_post(post)
        }), 201
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# ============================================
# GET ALL POSTS ROUTE
# ============================================

@post_bp.route('/api/get-posts', methods=['GET'])
@login_required
def get_posts():
    """Get all posts"""
    
    try:
        # Get pagination parameters
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        category = request.args.get('category', None)
        
        # Build query
        query = Post.query
        
        if category:
            query = query.filter_by(category=category)
        
        # Order by created_at descending
        query = query.order_by(Post.created_at.desc())
        
        # Paginate
        posts = query.paginate(page=page, per_page=per_page)
        
        return jsonify({
            'posts': [serialize_post(post) for post in posts.items],
            'total': posts.total,
            'pages': posts.pages,
            'current_page': page
        }), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================
# GET SINGLE POST ROUTE
# ============================================

@post_bp.route('/api/post/<int:post_id>', methods=['GET'])
@login_required
def get_post(post_id):
    """Get single post"""
    
    try:
        post = Post.query.get(post_id)
        
        if not post:
            return jsonify({'error': 'Post not found'}), 404
        
        return jsonify(serialize_post(post)), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================
# UPDATE POST ROUTE
# ============================================

@post_bp.route('/api/post/<int:post_id>', methods=['PUT'])
@login_required
def update_post(post_id):
    """Update post (adviser only)"""
    
    try:
        post = Post.query.get(post_id)
        
        if not post:
            return jsonify({'error': 'Post not found'}), 404
        
        if post.user_id != session['user_id']:
            return jsonify({'error': 'Unauthorized'}), 403
        
        data = request.get_json()
        
        # Update fields
        if 'title' in data:
            post.title = data['title']
        if 'content' in data:
            post.content = data['content']
        if 'category' in data:
            post.category = data['category']
        
        db.session.commit()
        
        return jsonify({
            'message': 'Post updated successfully',
            'post': serialize_post(post)
        }), 200
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# ============================================
# DELETE POST ROUTE
# ============================================

@post_bp.route('/api/post/<int:post_id>', methods=['DELETE'])
@login_required
def delete_post(post_id):
    """Delete post (adviser only)"""
    
    try:
        post = Post.query.get(post_id)
        
        if not post:
            return jsonify({'error': 'Post not found'}), 404
        
        if post.user_id != session['user_id']:
            return jsonify({'error': 'Unauthorized'}), 403
        
        db.session.delete(post)
        db.session.commit()
        
        return jsonify({'message': 'Post deleted successfully'}), 200
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# ============================================
# GET POSTS BY ADVISER ROUTE
# ============================================

@post_bp.route('/api/adviser/<int:adviser_id>/posts', methods=['GET'])
@login_required
def get_adviser_posts(adviser_id):
    """Get all posts by a specific adviser"""
    
    try:
        adviser = User.query.get(adviser_id)
        
        if not adviser or adviser.role != 'adviser':
            return jsonify({'error': 'Adviser not found'}), 404
        
        posts = Post.query.filter_by(user_id=adviser_id).order_by(Post.created_at.desc()).all()
        
        return jsonify({
            'adviser': adviser.to_dict(),
            'posts': [serialize_post(post) for post in posts]
        }), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def serialize_intercrop_discussion(post):
    return post.to_dict()


@post_bp.route('/api/intercrop-discussions', methods=['GET'])
@login_required
def get_intercrop_discussions():
    """Get intercrop discussion posts with replies."""

    try:
        posts = IntercropDiscussionPost.query.order_by(IntercropDiscussionPost.created_at.desc()).all()
        return jsonify({
            'posts': [serialize_intercrop_discussion(post) for post in posts]
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@post_bp.route('/api/intercrop-discussions', methods=['POST'])
@login_required
def create_intercrop_discussion():
    """Allow farmers and advisers to post intercrop information or suggestions."""

    try:
        data = request.get_json() or {}
        title = (data.get('title') or '').strip()
        content = (data.get('content') or '').strip()
        category = (data.get('category') or 'suggestion').strip().lower()

        if not title:
            return jsonify({'error': 'Title is required'}), 400
        if not content:
            return jsonify({'error': 'Content is required'}), 400

        if category not in {'information', 'suggestion', 'question', 'experience'}:
            category = 'suggestion'

        post = IntercropDiscussionPost(
            user_id=session['user_id'],
            title=title,
            content=content,
            category=category
        )
        db.session.add(post)
        db.session.commit()

        return jsonify({
            'message': 'Intercrop post added successfully',
            'post': serialize_intercrop_discussion(post)
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@post_bp.route('/api/intercrop-discussions/<int:post_id>/replies', methods=['POST'])
@login_required
def create_intercrop_discussion_reply(post_id):
    """Allow farmers and advisers to reply to an intercrop discussion post."""

    try:
        post = IntercropDiscussionPost.query.get(post_id)
        if not post:
            return jsonify({'error': 'Post not found'}), 404

        data = request.get_json() or {}
        content = (data.get('content') or '').strip()
        if not content:
            return jsonify({'error': 'Reply is required'}), 400

        reply = IntercropDiscussionReply(
            post_id=post.id,
            user_id=session['user_id'],
            content=content
        )
        db.session.add(reply)
        db.session.commit()

        return jsonify({
            'message': 'Reply added successfully',
            'reply': reply.to_dict()
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
