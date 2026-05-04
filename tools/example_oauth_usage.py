"""
Example: Using OAuth 2.0 tools in JARVIS
=========================================

This demonstrates how to use the new OAuth tools after setup.

Prerequisites:
1. Run: python setup_oauth.py
2. Complete OAuth configuration
3. Run this script
"""

from jarvis.tools.builtin.gmail_oauth_tool import GmailOAuthTool
from jarvis.tools.builtin.gdrive_oauth_tool import GDriveOAuthTool
from jarvis.tools.builtin.github_oauth_tool import GitHubOAuthTool

def example_gmail():
    """Example: Gmail operations."""
    print("\n" + "=" * 60)
    print("  Gmail OAuth Example")
    print("=" * 60)

    gmail = GmailOAuthTool()

    # List recent emails
    print("\n[1] Listing recent emails...")
    result = gmail.execute(operation="list", max_results=5)

    if result.success:
        print(f"✅ Found {result.data['count']} emails:")
        for email in result.data['emails']:
            print(f"   • {email['subject']} (from: {email['from']})")
    else:
        print(f"❌ Error: {result.error}")

    # Search for unread emails
    print("\n[2] Searching unread emails...")
    result = gmail.execute(
        operation="search",
        query="is:unread",
        max_results=3
    )

    if result.success:
        print(f"✅ Found {result.data['count']} unread emails:")
        for email in result.data['emails']:
            print(f"   • {email['subject']}")
    else:
        print(f"❌ Error: {result.error}")

def example_gdrive():
    """Example: Google Drive operations."""
    print("\n" + "=" * 60)
    print("  Google Drive OAuth Example")
    print("=" * 60)

    gdrive = GDriveOAuthTool()

    # List recent files
    print("\n[1] Listing recent files...")
    result = gdrive.execute(operation="list", max_results=10)

    if result.success:
        print(f"✅ Found {result.data['count']} files:")
        for file in result.data['files']:
            size = f"{file['size'] // 1024} KB" if file['size'] else "N/A"
            print(f"   • {file['name']} ({file['mime_type']}, {size})")
    else:
        print(f"❌ Error: {result.error}")

    # Search for PDFs
    print("\n[2] Searching PDF files...")
    result = gdrive.execute(
        operation="search",
        query="name contains 'pdf'",
        mime_type="application/pdf",
        max_results=5
    )

    if result.success:
        print(f"✅ Found {result.data['count']} PDFs:")
        for file in result.data['files']:
            print(f"   • {file['name']}")
    else:
        print(f"❌ Error: {result.error}")

    # Download a file (example - you need a real file_id)
    print("\n[3] Download example (skipped - need real file_id)")
    print("    To download:")
    print("    result = gdrive.execute(")
    print("        operation='download',")
    print("        file_id='your-file-id',")
    print("        download_path='./downloaded_file.pdf'")
    print("    )")

def example_github():
    """Example: GitHub operations."""
    print("\n" + "=" * 60)
    print("  GitHub OAuth Example")
    print("=" * 60)

    github = GitHubOAuthTool()

    # List repositories
    print("\n[1] Listing your repositories...")
    result = github.execute(operation="list_repos", max_results=5)

    if result.success:
        print(f"✅ Found {result.data['count']} repos:")
        for repo in result.data['repos']:
            stars = repo['stars']
            lang = repo['language']
            print(f"   • {repo['name']} ({lang}, ⭐{stars})")
    else:
        print(f"❌ Error: {result.error}")
        if 'hint' in result.metadata:
            print(f"   💡 {result.metadata['hint']}")

    # List commits (example - you need a real repo)
    print("\n[2] List commits example (skipped - need real repo)")
    print("    To list commits:")
    print("    result = github.execute(")
    print("        operation='list_commits',")
    print("        repo='owner/repo-name',")
    print("        max_results=10")
    print("    )")

def example_rag_pipeline():
    """Example: Complete RAG pipeline with OAuth."""
    print("\n" + "=" * 60)
    print("  RAG Pipeline with OAuth - Complete Example")
    print("=" * 60)

    gdrive = GDriveOAuthTool()

    print("\n[Scenario] Ingest PDFs from Google Drive into RAG")

    # Step 1: Search for PDFs in Drive
    print("\n[1] Searching for PDF documents in Drive...")
    result = gdrive.execute(
        operation="search",
        query="mimeType='application/pdf'",
        max_results=10
    )

    if not result.success:
        print(f"❌ Search failed: {result.error}")
        return

    print(f"✅ Found {result.data['count']} PDFs")

    # Step 2: Download each PDF
    from pathlib import Path
    download_dir = Path("./temp_downloads")
    download_dir.mkdir(exist_ok=True)

    downloaded_files = []

    for idx, file in enumerate(result.data['files'][:3], 1):  # Limit to 3 for demo
        print(f"\n[2.{idx}] Downloading: {file['name']}")

        download_path = download_dir / file['name']
        dl_result = gdrive.execute(
            operation="download",
            file_id=file['id'],
            download_path=str(download_path)
        )

        if dl_result.success:
            print(f"     ✅ Saved to: {dl_result.data['path']}")
            downloaded_files.append(dl_result.data['path'])
        else:
            print(f"     ❌ Download failed: {dl_result.error}")

    # Step 3: Ingest into RAG (placeholder)
    if downloaded_files:
        print(f"\n[3] Ingesting {len(downloaded_files)} files into RAG...")
        print("    (This would call your RAG ingestion pipeline)")
        print("    Example:")
        print("    from ingestion.document_loader import DocumentLoader")
        print("    loader = DocumentLoader()")
        print("    for file_path in downloaded_files:")
        print("        loader.ingest(file_path)")

    print("\n✅ RAG pipeline complete!")

def main():
    """Run all examples."""
    print("""
╔════════════════════════════════════════════════════════════╗
║                                                            ║
║         JARVIS OAuth 2.0 - Usage Examples                 ║
║                                                            ║
║  This demonstrates the OAuth tools in action.             ║
║  Make sure you've run 'python setup_oauth.py' first!      ║
║                                                            ║
╚════════════════════════════════════════════════════════════╝
""")

    while True:
        print("\nSelect an example:")
        print("  [1] Gmail OAuth")
        print("  [2] Google Drive OAuth")
        print("  [3] GitHub OAuth")
        print("  [4] Complete RAG Pipeline (Drive → Download → Ingest)")
        print("  [5] Exit")

        choice = input("\nChoice (1-5): ").strip()

        if choice == '1':
            try:
                example_gmail()
            except Exception as e:
                print(f"\n❌ Error: {e}")
                print("\nMake sure you've run 'python setup_oauth.py' first!")
        elif choice == '2':
            try:
                example_gdrive()
            except Exception as e:
                print(f"\n❌ Error: {e}")
                print("\nMake sure you've run 'python setup_oauth.py' first!")
        elif choice == '3':
            try:
                example_github()
            except Exception as e:
                print(f"\n❌ Error: {e}")
                print("\nMake sure you've configured GitHub token!")
        elif choice == '4':
            try:
                example_rag_pipeline()
            except Exception as e:
                print(f"\n❌ Error: {e}")
                print("\nMake sure you've run 'python setup_oauth.py' first!")
        elif choice == '5':
            print("\nGoodbye!")
            break
        else:
            print("❌ Invalid choice. Please enter 1-5.")

if __name__ == '__main__':
    main()
