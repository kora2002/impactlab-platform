from rest_framework.pagination import PageNumberPagination


class PaginationStandard(PageNumberPagination):
    """Pagination des listes de l'API : 50 éléments par page, 200 au maximum.

    Le client peut demander ?page=N et ?page_size=N. Les écrans assemblent les
    pages suivantes (frontend/src/services/api.js) pour garder une liste complète.
    """

    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 200
