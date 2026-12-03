from ptc.apps.lite import Lite
from ptc.mcp import ParaViewMCP

from trame.widgets import llm
from trame_llm.core import LLMClient, ProgressType

# -----------------------------------------------------------------------------
# ParaView starting state
# -----------------------------------------------------------------------------

# This do not work with conda (no example directory)
# IMAGE_STATE = str(Path(__file__).with_name("can-state.png").resolve())

# simple.LoadState(
#     IMAGE_STATE,
#     data_directory=str(ptc.PARAVIEW_EXAMPLES),
#     restrict_to_data_directory=True,
# )

# simple.Cone()
# simple.Show()

# -----------------------------------------------------------------------------
# Lite Application setup
# -----------------------------------------------------------------------------

app = Lite()
llm_client = LLMClient()
llm_client.register_mcp(ParaViewMCP(app))

with app.ui:
    llm.Chat(
        app_name="paraview",
        enabled_message_types=[
            ProgressType.REQUEST,
            # ProgressType.USER,
            # ProgressType.LLM,
            ProgressType.LLM_RESPONSE,
            # ProgressType.MCP_SELECTION,
            ProgressType.MCP,
            ProgressType.MCP_ERROR,
            # ProgressType.TOOL,
            # ProgressType.RESULT,
            # ProgressType.COMPLETE,
            ProgressType.ERROR,
        ],
        llm_client=llm_client,
    )

app.start()
