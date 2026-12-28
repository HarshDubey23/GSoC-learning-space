import solara
from matplotlib.figure import Figure
from mesa.visualization import Slider, SolaraViz, SpaceRenderer
from mesa.visualization.components import AgentPortrayalStyle, PropertyLayerStyle
from mesa.visualization.utils import update_counter

from model import City, CityScenario, Truck

COLORS = {"saved": "#0b7a3b", "dead": "#6b6a66"}


def agent_style(agent):
    if isinstance(agent, Truck):
        return AgentPortrayalStyle(color="#2a78d6", marker="s", size=90, zorder=3)
    if agent.status == "waiting":
        # Trees with little water are drawn smaller
        return AgentPortrayalStyle(
            color="#7cc47f", marker="o", size=15 + 0.6 * agent.water.value
        )
    marker = "o" if agent.status == "saved" else "x"
    return AgentPortrayalStyle(color=COLORS[agent.status], marker=marker, size=40)


def layer_style(name):
    if name == "heat":
        return PropertyLayerStyle(color="#eb6834", alpha=0.5, vmin=1, vmax=2)


def draw_space(ax):
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])


def counts_until_now(model):
    """The recorder stores a time when the model leaves it, so add the current one."""
    counts = model.recorder.datasets["trees"].to_pandas()
    counts.loc[len(counts)] = [model.time, model.saved, model.dead]
    return counts


@solara.component
def SavedAndDead(model):
    update_counter.get()
    counts = counts_until_now(model)
    fig = Figure(figsize=(5, 3), layout="constrained")
    ax = fig.subplots()
    for name, color in COLORS.items():
        ax.plot(counts.time, counts[name], color=color, label=name)
    ax.set(xlabel="Hours", ylabel="Trees", xlim=(0, model.scenario.hours))
    ax.set_ylim(0, len(model.trees))
    ax.legend(frameon=False)
    solara.FigureMatplotlib(fig)


model_params = {
    "rng": {"type": "InputText", "value": 1, "label": "City (random seed)"},
    "trees": Slider("Trees", 60, 10, 200, 10),
    "trucks": Slider("Trucks", 1, 1, 5),
    "tank": {
        "type": "Select",
        "value": None,
        "values": [None, 1, 2, 5, 10, 20],
        "label": "Trees per full tank (empty: no limit)",
    },
    "first_to_die": {
        "type": "Select",
        "value": False,
        "values": [False, True],
        "label": "First to die (otherwise nearest)",
    },
    "skip_lost": {
        "type": "Select",
        "value": False,
        "values": [False, True],
        "label": "Skip trees that are lost",
    },
    "look_ahead": {
        "type": "Select",
        "value": False,
        "values": [False, True],
        "label": "Try both rules on a copy first (slow)",
    },
    "error": Slider("Error in the water", 0.0, 0.0, 1.0, 0.25),
    "radio": Slider("Radio range (-1: none)", 38, -1, 38, 1),
    "one_depot": {
        "type": "Select",
        "value": True,
        "values": [True, False],
        "label": "All trucks start at one depot",
    },
}

model = City(CityScenario(trees=60, trucks=1, rng=1))
renderer = (
    SpaceRenderer(model, backend="matplotlib")
    .setup_property_layer(layer_style)
    .setup_agents(agent_style)
)
renderer.render()
renderer.post_process = draw_space

page = SolaraViz(
    model,
    renderer,
    components=[SavedAndDead],
    model_params=model_params,
    name="Trees in a heat wave",
)
page  # noqa: B018
