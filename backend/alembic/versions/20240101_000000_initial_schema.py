"""Initial schema for viral video discovery platform

Revision ID: 20240101_000000
Revises: 
Create Date: 2024-01-01 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '20240101_000000'
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    # Create enum types
    video_status_enum = sa.Enum('verified', 'partially_verified', 'rejected', 'pending', name='videostatus')
    video_status_enum.create(op.get_bind(), checkfirst=True)

    category_enum = sa.Enum(
        'technology', 'artificial_intelligence', 'entertainment', 'gaming', 'sports',
        'education', 'business', 'finance', 'science', 'travel', 'food', 'lifestyle',
        'music', 'news', 'comedy', 'health_and_fitness', 'other',
        name='category'
    )
    category_enum.create(op.get_bind(), checkfirst=True)

    discovery_job_status_enum = sa.Enum('pending', 'running', 'completed', 'failed', name='discoveryjobstatus')
    discovery_job_status_enum.create(op.get_bind(), checkfirst=True)

    # Videos table
    op.create_table(
        'videos',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(500), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('original_url', sa.String(2000), nullable=False),
        sa.Column('thumbnail_url', sa.String(1000), nullable=True),
        sa.Column('creator_name', sa.String(500), nullable=True),
        sa.Column('source_platform', sa.String(100), nullable=True),
        sa.Column('category', sa.String(50), nullable=True),
        sa.Column('tags', sa.JSON(), nullable=True),
        sa.Column('summary', sa.Text(), nullable=True),
        sa.Column('published_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('last_verified_at', sa.DateTime(), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='pending'),
        sa.Column('verification_confidence', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('verified_view_count', sa.Integer(), nullable=True),
        sa.Column('verified_like_count', sa.Integer(), nullable=True),
        sa.Column('verified_comment_count', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('original_url', name='uq_videos_original_url'),
    )
    op.create_index('ix_videos_id', 'videos', ['id'], unique=False)
    op.create_index('ix_videos_status', 'videos', ['status'], unique=False)
    op.create_index('ix_videos_category', 'videos', ['category'], unique=False)
    op.create_index('ix_videos_published_at', 'videos', ['published_at'], unique=False)
    op.create_index('ix_videos_source_platform', 'videos', ['source_platform'], unique=False)

    # Video metrics table
    op.create_table(
        'video_metrics',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('video_id', sa.Integer(), nullable=False),
        sa.Column('view_count', sa.Integer(), nullable=True),
        sa.Column('like_count', sa.Integer(), nullable=True),
        sa.Column('comment_count', sa.Integer(), nullable=True),
        sa.Column('share_count', sa.Integer(), nullable=True),
        sa.Column('captured_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('source_url', sa.String(2000), nullable=True),
        sa.ForeignKeyConstraint(['video_id'], ['videos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_video_metrics_id', 'video_metrics', ['id'], unique=False)
    op.create_index('ix_video_metrics_video_id', 'video_metrics', ['video_id'], unique=False)
    op.create_index('ix_video_metrics_captured_at', 'video_metrics', ['captured_at'], unique=False)

    # Video verifications table
    op.create_table(
        'video_verifications',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('video_id', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default='pending'),
        sa.Column('confidence', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('verified_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('url_resolves', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('has_video_content', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('thumbnail_valid', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('metadata_consistent', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('issues', sa.JSON(), nullable=True),
        sa.Column('verification_method', sa.String(50), nullable=True),
        sa.Column('verification_details', sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(['video_id'], ['videos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_video_verifications_id', 'video_verifications', ['id'], unique=False)
    op.create_index('ix_video_verifications_video_id', 'video_verifications', ['video_id'], unique=False)

    # Trending rankings table
    op.create_table(
        'trending_rankings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('video_id', sa.Integer(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('rank_date', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('ranking_reason', sa.Text(), nullable=True),
        sa.Column('score', sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(['video_id'], ['videos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_trending_rankings_id', 'trending_rankings', ['id'], unique=False)
    op.create_index('ix_trending_rankings_video_id', 'trending_rankings', ['video_id'], unique=False)
    op.create_index('ix_trending_rankings_rank_date', 'trending_rankings', ['rank_date'], unique=False)
    op.create_index('ix_trending_rankings_position', 'trending_rankings', ['position'], unique=False)

    # Viral scores table
    op.create_table(
        'viral_scores',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('video_id', sa.Integer(), nullable=False),
        sa.Column('calculated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('view_growth_score', sa.Float(), nullable=True),
        sa.Column('engagement_rate_score', sa.Float(), nullable=True),
        sa.Column('engagement_growth_score', sa.Float(), nullable=True),
        sa.Column('recency_score', sa.Float(), nullable=True),
        sa.Column('cross_source_score', sa.Float(), nullable=True),
        sa.Column('topic_momentum_score', sa.Float(), nullable=True),
        sa.Column('total_score', sa.Float(), nullable=False),
        sa.Column('confidence', sa.Float(), nullable=False, server_default='1.0'),
        sa.Column('score_breakdown', sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(['video_id'], ['videos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_viral_scores_id', 'viral_scores', ['id'], unique=False)
    op.create_index('ix_viral_scores_video_id', 'viral_scores', ['video_id'], unique=False)
    op.create_index('ix_viral_scores_calculated_at', 'viral_scores', ['calculated_at'], unique=False)

    # AI insights table
    op.create_table(
        'ai_insights',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('insight_type', sa.String(50), nullable=False),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('confidence', sa.Float(), nullable=False, server_default='1.0'),
        sa.Column('related_videos', sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_ai_insights_id', 'ai_insights', ['id'], unique=False)
    op.create_index('ix_ai_insights_created_at', 'ai_insights', ['created_at'], unique=False)
    op.create_index('ix_ai_insights_insight_type', 'ai_insights', ['insight_type'], unique=False)

    # Discovery jobs table
    op.create_table(
        'discovery_jobs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('job_type', sa.String(50), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default='pending'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('started_at', sa.DateTime(), nullable=True),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('result_summary', sa.JSON(), nullable=True),
        sa.Column('provider_names', sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_discovery_jobs_id', 'discovery_jobs', ['id'], unique=False)
    op.create_index('ix_discovery_jobs_status', 'discovery_jobs', ['status'], unique=False)
    op.create_index('ix_discovery_jobs_created_at', 'discovery_jobs', ['created_at'], unique=False)

    # Source providers table
    op.create_table(
        'source_providers',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('display_name', sa.String(200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('is_active', sa.String(), nullable=False, server_default='true'),
        sa.Column('priority', sa.Integer(), nullable=False, server_default='100'),
        sa.Column('config', sa.JSON(), nullable=True),
        sa.Column('reliability_score', sa.Float(), nullable=False, server_default='1.0'),
        sa.Column('last_success_at', sa.DateTime(), nullable=True),
        sa.Column('last_failure_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', name='uq_source_providers_name'),
    )
    op.create_index('ix_source_providers_id', 'source_providers', ['id'], unique=False)
    op.create_index('ix_source_providers_is_active', 'source_providers', ['is_active'], unique=False)

    # Video sources table (many-to-many: videos <-> providers)
    op.create_table(
        'video_sources',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('video_id', sa.Integer(), nullable=False),
        sa.Column('provider_name', sa.String(100), nullable=False),
        sa.Column('source_url', sa.String(2000), nullable=False),
        sa.Column('source_metadata', sa.JSON(), nullable=True),
        sa.Column('is_primary', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['video_id'], ['videos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_video_sources_id', 'video_sources', ['id'], unique=False)
    op.create_index('ix_video_sources_video_id', 'video_sources', ['video_id'], unique=False)
    op.create_index('ix_video_sources_provider_name', 'video_sources', ['provider_name'], unique=False)

    # Agent execution logs table
    op.create_table(
        'agent_execution_logs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('agent_name', sa.String(100), nullable=False),
        sa.Column('execution_id', sa.String(100), nullable=False),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('started_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('duration_ms', sa.Float(), nullable=True),
        sa.Column('input_data', sa.JSON(), nullable=True),
        sa.Column('output_data', sa.JSON(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_agent_execution_logs_id', 'agent_execution_logs', ['id'], unique=False)
    op.create_index('ix_agent_execution_logs_agent_name', 'agent_execution_logs', ['agent_name'], unique=False)
    op.create_index('ix_agent_execution_logs_execution_id', 'agent_execution_logs', ['execution_id'], unique=False)

def downgrade() -> None:
    op.drop_table('agent_execution_logs')
    op.drop_table('video_sources')
    op.drop_table('source_providers')
    op.drop_table('discovery_jobs')
    op.drop_table('ai_insights')
    op.drop_table('viral_scores')
    op.drop_table('trending_rankings')
    op.drop_table('video_verifications')
    op.drop_table('video_metrics')
    op.drop_table('videos')

    # Drop enums
    sa.Enum(name='videostatus').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='category').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='discoveryjobstatus').drop(op.get_bind(), checkfirst=True)
