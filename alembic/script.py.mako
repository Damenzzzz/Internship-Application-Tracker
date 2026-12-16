from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


<%!
def clean(body):
    return "\n".join(line.rstrip() for line in (body or "pass").splitlines() if not line.strip().startswith(chr(35))).strip() or "pass"
%>def upgrade():
    ${clean(upgrades)}


def downgrade():
    ${clean(downgrades)}
