"""视图模块导出"""
from .auth import login, logout, image_code, home
from .category import (
    category_list, category_add, category_detail, category_edit, category_delete,
)
from .book import (
    book_list, book_add, book_detail, book_edit, book_delete, book_multi_import,
    book_batch_delete, book_export, book_borrow,
)
from .borrow import (
    borrow_list, borrow_add, borrow_detail, borrow_edit, borrow_delete, borrow_return,
    borrow_batch_return, borrow_export,
)
from .chart import (
    chart_index, chart_category_book, chart_borrow_status, chart_borrow_trend,
)
from .log import log_list
from .user_manage import (
    user_list, user_detail, user_add, user_edit, user_reset_pwd, user_delete,
)
from .role import (
    role_list, role_detail, role_add, role_edit, role_delete,
)
