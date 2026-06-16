#!/usr/bin/env python3
"""
Test for the web site generation pipeline

Tests:
1. File extraction from agent response
2. Saving files in correct structure
3. New format "### File: path/to/file"
"""

import sys
sys.path.insert(0, '/workspace')

from utils.project_builder import CodeExtractor, ProjectBuilder
from pathlib import Path
import tempfile
import shutil


def test_code_extractor():
    print("=" * 60)
    print("TEST 1: Code extraction from agent response")
    print("=" * 60)

    agent_response = """
I created a coffee shop website. Here are the files:

### File: index.html
```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Coffee House</title>
    <link rel="stylesheet" href="css/styles.css">
</head>
<body>
    <header>
        <h1>Coffee House</h1>
    </header>
    <main>
        <section class="hero">
            <p>Best coffee in town</p>
        </section>
    </main>
    <script src="js/script.js"></script>
</body>
</html>
```

### File: css/styles.css
```css
* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: 'Arial', sans-serif;
    background: #f5f5f5;
}

header {
    background: #6f4e37;
    color: white;
    padding: 2rem;
    text-align: center;
}

.hero {
    padding: 4rem 2rem;
    text-align: center;
}
```

### File: js/script.js
```javascript
document.addEventListener('DOMContentLoaded', () => {
    console.log('Coffee House site loaded');

    const header = document.querySelector('header');
    header.addEventListener('click', () => {
        alert('Welcome to Coffee House!');
    });
});
```
"""

    files = CodeExtractor.extract_files(agent_response)

    print(f"\nFiles found: {len(files)}")
    assert len(files) == 3, f"Expected 3 files, found {len(files)}"

    for f in files:
        print(f"  {f.filename} ({f.file_type}) - subdir: '{f.subdir}'")
        assert len(f.content) > 0, f"File {f.filename} is empty"

    filenames = [f.filename for f in files]
    assert "index.html" in filenames, "index.html not found"
    assert "styles.css" in filenames, "styles.css not found"
    assert "script.js" in filenames, "script.js not found"

    css_file = next(f for f in files if f.filename == "styles.css")
    js_file = next(f for f in files if f.filename == "script.js")
    assert css_file.subdir == "css", f"CSS should be in subdir 'css', got '{css_file.subdir}'"
    assert js_file.subdir == "js", f"JS should be in subdir 'js', got '{js_file.subdir}'"

    print("\nTEST 1 PASSED")
    return files


def test_project_builder(files):
    print("\n" + "=" * 60)
    print("TEST 2: Project building and file saving")
    print("=" * 60)

    temp_dir = Path(tempfile.mkdtemp(prefix="test_project_"))
    print(f"\nTemp directory: {temp_dir}")

    try:
        builder = ProjectBuilder.__new__(ProjectBuilder)
        builder.project_name = "coffee_house"
        builder.project_dir = temp_dir
        builder.files = files
        from utils.logger import get_logger
        builder.logger = get_logger("test_builder")

        saved_paths = []
        for f in files:
            path = builder._save_file(f)
            if path:
                saved_paths.append(path)

        print(f"\nFiles saved: {len(saved_paths)}")

        print("\nProject structure:")
        for file_path in sorted(temp_dir.rglob("*")):
            if file_path.is_file():
                rel_path = file_path.relative_to(temp_dir)
                size = file_path.stat().st_size
                print(f"  {rel_path} ({size} bytes)")

        assert (temp_dir / "index.html").exists(), "index.html not created"
        assert (temp_dir / "css" / "styles.css").exists(), "css/styles.css not created"
        assert (temp_dir / "js" / "script.js").exists(), "js/script.js not created"

        html_content = (temp_dir / "index.html").read_text()
        assert "Coffee House" in html_content, "Wrong HTML content"
        assert 'href="css/styles.css"' in html_content, "Wrong CSS link"
        assert 'src="js/script.js"' in html_content, "Wrong JS link"

        css_content = (temp_dir / "css" / "styles.css").read_text()
        assert "font-family" in css_content, "Wrong CSS content"

        js_content = (temp_dir / "js" / "script.js").read_text()
        assert "DOMContentLoaded" in js_content, "Wrong JS content"

        print("\nTEST 2 PASSED")

        return temp_dir

    except Exception as e:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise e


def test_full_pipeline():
    print("\n" + "=" * 60)
    print("TEST 3: Full website creation pipeline")
    print("=" * 60)

    files = test_code_extractor()
    project_dir = test_project_builder(files)

    print("\n" + "=" * 60)
    print("ALL TESTS PASSED!")
    print("=" * 60)
    print(f"\nProject created at: {project_dir}")
    print("\nStructure:")
    for file_path in sorted(project_dir.rglob("*")):
        if file_path.is_file():
            rel_path = file_path.relative_to(project_dir)
            print(f"  - {rel_path}")

    print("\nTo open the site, run:")
    print(f"   cd {project_dir}")
    print("   python -m http.server 8080")
    print("   Then open http://localhost:8080 in browser")

    print(f"\nDirectory saved for viewing: {project_dir}")

    return project_dir


if __name__ == "__main__":
    try:
        test_full_pipeline()
    except AssertionError as e:
        print(f"\nTest error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\nCritical error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
