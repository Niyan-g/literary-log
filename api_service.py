import requests

def fetch_books(query="subject:classics"):
    url = "https://openlibrary.org/search.json"
    # Passing params lets requests URL-encode the query, so searches with
    # spaces, '&', '#' etc. work correctly.
    # Open Library only returns a few fields by default, so we ask for
    # exactly the ones we use.
    fields = "key,title,author_name,first_publish_year,cover_i,number_of_pages_median,subject"
    params = {"q": query, "limit": 12, "fields": fields}
    headers = {
        "User-Agent": "MyBookApp/1.0 (contact@example.com)"
    }

    try:
        response = requests.get(url, params=params, headers=headers, timeout=5)
        if response.status_code != 200:
            return []
            
        data = response.json()
        books = []
        
        for item in data.get('docs', []):
            cover_id = item.get('cover_i')
            # Always construct HTTPS cover image links
            if cover_id:
                cover_url = f"https://covers.openlibrary.org/b/id/{cover_id}-L.jpg"
            else:
                cover_url = "https://placehold.co/200x300/2a2d34/ffffff?text=No+Cover"
                
            authors = item.get('author_name', ['Unknown Author'])
            subjects = item.get('subject', [])

            books.append({
                'ol_key': item.get('key'),            # e.g. "/works/OL45804W"
                'title': item.get('title', 'Untitled'),
                'author': authors[0] if isinstance(authors, list) else authors,
                'year': item.get('first_publish_year'),           # None if unknown
                'pages': item.get('number_of_pages_median'),      # None if unknown
                'genre': subjects[0] if subjects else None,       # first subject only
                'cover': cover_url,
                'cover_url': cover_url
            })
            
        return books
        
    except Exception as e:
        print(f"Error fetching from Open Library: {e}")
        return []