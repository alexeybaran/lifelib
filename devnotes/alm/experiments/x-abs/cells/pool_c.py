"""Pool rows from representation (c): the kernel."""


def orig(view):
    if nested == 1 and view % vpp != 0:      # loans -> views -> months (project_views)
        return Kern.run_date(view // vpp, Views.date(view))[Views.shock(view) + 1]
    return Kern.run(view)[0]


def unit(view):
    return Kern.run_new(view)[0]
