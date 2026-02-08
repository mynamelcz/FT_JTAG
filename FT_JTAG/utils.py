def split_list(data_list, max_len):
    """
    Split a list into chunks of max_len.

    Args:
        data_list: The list to split
        max_len: Maximum length of each chunk

    Yields:
        tuple: (index, chunk) where index is the starting position and chunk is the sublist
    """
    last_len = len(data_list)
    index = 0
    while max_len <= last_len:
        yield index, data_list[index:index + max_len]
        index += max_len
        last_len -= max_len
    if last_len:
        yield index, data_list[index:index + last_len]
