from django import template


register = template.Library()


@register.inclusion_tag('search/pagination.html', takes_context=True)
def show_pagination(context, pages_to_show=5):
    """
    Show pagination for search results
    """
    current_page = context.get('current_page', 1)
    total_pages = context.get('total_pages', 1)
    
    # Calculate page range to show
    start_page = max(1, current_page - pages_to_show // 2)
    end_page = min(total_pages, start_page + pages_to_show - 1)
    
    # Adjust start_page if we're near the end
    if end_page - start_page + 1 < pages_to_show:
        start_page = max(1, end_page - pages_to_show + 1)
    
    page_range = range(start_page, end_page + 1)
    
    context.update({
        'page_range': page_range,
        'has_previous': context.get('has_previous', False),
        'has_next': context.get('has_next', False),
        'prev_page': context.get('prev_page', 1),
        'next_page': context.get('next_page', 1),
        'total_pages': total_pages,
    })
    
    return context


@register.filter
def get_range(value):
    """
    Create a range for pagination
    """
    return range(1, value + 1)


@register.filter
def highlight_search_terms(text, terms):
    """
    Highlight search terms in text
    """
    if not terms or not text:
        return text
    
    import re
    for term in terms.split():
        pattern = re.compile(re.escape(term), re.IGNORECASE)
        text = pattern.sub(f'<mark>{term}</mark>', text)
    
    return text
