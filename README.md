# TheWu99｜公开知识网站

[TheWu99.com](https://thewu99.com/) — 公开博客、Math for AI、道德经、历史地理。

## Publishing

Add a static HTML article under `blogs/` with an `<article>`, `<h1>`, description meta tag and optional `<time datetime="YYYY-MM-DD">`. A push to main runs the Pages workflow, which generates the public homepage article list, blog cards, canonical metadata, sitemap, llms.txt and RSS. Drafts and noindex articles are excluded. Private materials must not be committed here. Run `python3 -m unittest discover -s scripts -p "test_*.py"` for a local test. The workflow sends changed public URLs to IndexNow after deployment.
