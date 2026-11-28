<div align="center">

# RDDL-IDE

![Python Version](https://img.shields.io/badge/python-3.11%2B-blue)
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)

**A graphical IDE for writing, checking and running RDDL problems, with the planners of [pyRDDLGym](https://github.com/pyrddlgym-project/pyRDDLGym) built in.**

[Why RDDL-IDE?](#why-rddl-ide) &nbsp;&middot;&nbsp; [Installation](#installation) &nbsp;&middot;&nbsp; [Running the IDE](#running-the-ide)

<img src="screenshot.png" width="85%" alt="RDDL-IDE with a domain, an instance and a policy open side by side"/>

</div>

## Why RDDL-IDE?

- ✍️ **Made for RDDL.** Syntax highlighting, find and replace, and a breadcrumb bar that shows where the cursor is in the domain and jumps there.
- 🐞 **Errors where they are.** Checking a problem highlights the part of the domain or instance that pyRDDLGym's error points to, and summarizes its size, bounds and constraints.
- 🔍 **See the structure.** A dependency graph shows the fluents each CPF and the reward depend on, in the order pyRDDLGym evaluates them; click one to jump to its definition.
- 📦 **rddlrepository built in.** Open any domain and instance from [rddlrepository](https://github.com/pyrddlgym-project/rddlrepository), or register your own there.
- 🤖 **Plan in a few clicks.** Pick a built-in agent, [JaxPlan](https://github.com/pyrddlgym-project/pyRDDLGym-jax) (offline or online), [Gurobi](https://github.com/pyrddlgym-project/pyRDDLGym-gurobi) replanning or [Stable Baselines 3](https://github.com/pyrddlgym-project/pyRDDLGym-rl), and set it up in a form.
- 🎬 **Run, step and record.** Evaluate a policy with its visualizer, step through an episode to see the state, actions and intermediate fluents at every step, and record it as a movie.

## Installation

To install, you will need ``pyRDDLGym>=3.0`` from [here](https://github.com/pyrddlgym-project/pyRDDLGym), and for the GUI to work you also need ``pygments``, ``customtkinter`` and ``CtkMenuBar``. To run the various baselines, you will also need the 
[prerequisite packages](https://github.com/pyrddlgym-project). 

To install directly with pip with all the prerequisites:

```shell
pip install git+https://github.com/pyrddlgym-project/rddl-ide
```
## Running the IDE

To launch the IDE, simply type:

```shell
python -m rddl_ide.run
```
