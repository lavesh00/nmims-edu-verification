"""Unit tests for PDF generation functions."""
import os
import sys
import tempfile
from datetime import datetime, timezone
from unittest.mock import Mock, patch, MagicMock
import pytest

# Add app directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.routes.admin_routes import _generate_approval_pdf, _generate_rejection_pdf


class TestPDFGeneration:
    """Test suite for PDF generation functions."""
    
    @pytest.fixture
    def mock_conn(self):
        """Create a mock database connection."""
        conn = Mock()
        return conn
    
    @pytest.fixture
    def sample_request_data(self):
        """Sample verification request data."""
        return {
            'id': 'test-req-12345678',
            'first_name': 'John',
            'last_name': 'Doe',
            'student_number': 'STU001',
            'cgpa': '3.8',
            'year_of_passing': '2023',
            'semester': '2',
            'stream': 'Arts',
            'school_id': 'school-001',
            'campus_id': 'campus-001',
            'programme_id': 'prog-001',
            'receiver_email': 'john@example.com',
        }
    
    @pytest.fixture
    def sample_admin_data(self):
        """Sample admin user data."""
        return {
            'id': 'admin-001',
            'username': 'admin',
            'full_name': 'Admin User',
        }
    
    @patch('app.routes.admin_routes.execute_query')
    def test_generate_approval_pdf_success(
        self, mock_execute_query, mock_conn, sample_request_data, sample_admin_data
    ):
        """Test that approval PDF is generated successfully."""
        # Mock database queries for school, campus, programme lookups
        mock_execute_query.side_effect = [
            {'full_name': 'Test School'},  # school lookup
            {'name': 'Test Campus'},       # campus lookup
            {'name': 'Bachelor of Arts'},  # programme lookup
        ]
        
        with tempfile.TemporaryDirectory() as tmpdir:
            # Temporarily change upload dir
            with patch('app.routes.admin_routes.UPLOAD_DIR', tmpdir):
                doc_path, file_size = _generate_approval_pdf(
                    sample_request_data['id'],
                    sample_request_data,
                    sample_admin_data,
                    mock_conn
                )
                
                # Verify PDF was created
                assert os.path.exists(doc_path), "PDF file was not created"
                assert os.path.isfile(doc_path), "PDF path is not a file"
                assert file_size > 0, "PDF file size is zero"
                
                # Verify the file was written with content
                assert os.path.getsize(doc_path) == file_size, "File size mismatch"
    
    @patch('app.routes.admin_routes.execute_query')
    def test_rejection_pdf_success(
        self, mock_execute_query, mock_conn, sample_request_data
    ):
        """Test that rejection PDF is generated successfully."""
        rejection_reason = "Missing required documents"
        now = datetime.now(timezone.utc)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            # Temporarily change upload dir
            with patch('app.routes.admin_routes.UPLOAD_DIR', tmpdir):
                doc_path, file_size = _generate_rejection_pdf(
                    sample_request_data['id'],
                    sample_request_data,
                    rejection_reason,
                    now
                )
                
                # Verify PDF was created
                assert os.path.exists(doc_path), "Rejection PDF file was not created"
                assert os.path.isfile(doc_path), "Rejection PDF path is not a file"
                assert file_size > 0, "Rejection PDF file size is zero"
                
                # Verify the file was written with content
                assert os.path.getsize(doc_path) == file_size, "File size mismatch"
    
    @patch('app.routes.admin_routes.execute_query')
    def test_approval_pdf_creates_correct_directory(
        self, mock_execute_query, mock_conn, sample_request_data, sample_admin_data
    ):
        """Test that approval PDF creates the correct directory structure."""
        mock_execute_query.side_effect = [
            {'full_name': 'Test School'},
            {'name': 'Test Campus'},
            {'name': 'Bachelor of Arts'},
        ]
        
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch('app.routes.admin_routes.UPLOAD_DIR', tmpdir):
                doc_path, file_size = _generate_approval_pdf(
                    sample_request_data['id'],
                    sample_request_data,
                    sample_admin_data,
                    mock_conn
                )
                
                # Verify correct directory structure was created
                expected_dir = os.path.join(tmpdir, "approved_documents")
                assert os.path.exists(expected_dir), "approved_documents directory was not created"
                assert doc_path.startswith(expected_dir), "PDF not in correct directory"
    
    @patch('app.routes.admin_routes.execute_query')
    def test_rejection_pdf_creates_correct_directory(
        self, mock_execute_query, mock_conn, sample_request_data
    ):
        """Test that rejection PDF creates the correct directory structure."""
        rejection_reason = "Invalid documents"
        now = datetime.now(timezone.utc)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch('app.routes.admin_routes.UPLOAD_DIR', tmpdir):
                doc_path, file_size = _generate_rejection_pdf(
                    sample_request_data['id'],
                    sample_request_data,
                    rejection_reason,
                    now
                )
                
                # Verify correct directory structure was created
                expected_dir = os.path.join(tmpdir, "rejection_documents")
                assert os.path.exists(expected_dir), "rejection_documents directory was not created"
                assert doc_path.startswith(expected_dir), "PDF not in correct directory"
    
    @patch('app.routes.admin_routes.execute_query')
    def test_approval_pdf_filename_format(
        self, mock_execute_query, mock_conn, sample_request_data, sample_admin_data
    ):
        """Test that approval PDF has correct filename format."""
        mock_execute_query.side_effect = [
            {'full_name': 'Test School'},
            {'name': 'Test Campus'},
            {'name': 'Bachelor of Arts'},
        ]
        
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch('app.routes.admin_routes.UPLOAD_DIR', tmpdir):
                doc_path, file_size = _generate_approval_pdf(
                    sample_request_data['id'],
                    sample_request_data,
                    sample_admin_data,
                    mock_conn
                )
                
                # Verify filename format
                filename = os.path.basename(doc_path)
                assert filename.startswith("verification_"), "Approval PDF filename format incorrect"
                assert filename.endswith(".pdf"), "Approval PDF file extension incorrect"
    
    def test_rejection_pdf_filename_format(
        self, mock_conn, sample_request_data
    ):
        """Test that rejection PDF has correct filename format."""
        rejection_reason = "Incomplete submission"
        now = datetime.now(timezone.utc)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch('app.routes.admin_routes.UPLOAD_DIR', tmpdir):
                doc_path, file_size = _generate_rejection_pdf(
                    sample_request_data['id'],
                    sample_request_data,
                    rejection_reason,
                    now
                )
                
                # Verify filename format
                filename = os.path.basename(doc_path)
                assert filename.startswith("rejection_"), "Rejection PDF filename format incorrect"
                assert filename.endswith(".pdf"), "Rejection PDF file extension incorrect"
