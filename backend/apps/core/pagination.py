import math

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class StandardPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "pageSize"
    max_page_size = 100

    def get_paginated_response(self, data):
        total_items = self.page.paginator.count
        page_size = self.get_page_size(self.request) or self.page_size
        total_pages = math.ceil(total_items / page_size) if page_size else 1
        return Response(
            {
                "data": data,
                "pagination": {
                    "page": self.page.number,
                    "pageSize": page_size,
                    "totalItems": total_items,
                    "totalPages": total_pages,
                },
            }
        )
