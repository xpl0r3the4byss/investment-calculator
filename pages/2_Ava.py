from auth import require_auth
require_auth()

from child_page import render_child_page
from children_config import CHILDREN

render_child_page(CHILDREN[1])
