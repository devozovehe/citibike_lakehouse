def extract_filename_from_url(url):
    """
    Extracts the filename from a given URL.

    Args:
        url (str): The URL from which to extract the filename.

    Returns:
        str: The extracted filename.
    """
    return url.split("/")[-1].split(".")[0]
