from contextlib import suppress

from paraview import servermanager, simple

PXM = servermanager.ProxyManager()


class ParaViewMCP:
    def __init__(self, app):
        self.app = app

    def render(self):
        self.app.update()

    def update_active(self, proxy=None):
        simple.SetActiveSource(proxy)
        if self.app.ctrl.on_active_proxy_change.exists():
            self.app.ctrl.on_active_proxy_change()

    def pipeline_changed(self):
        if self.app.ctrl.on_data_change.exists():
            self.app.ctrl.on_data_change()

    def update_visibility(self):
        if self.app.ctrl.on_data_change.exists():
            self.app.ctrl.on_data_change()

    def get_proxy_name(self, proxy):
        group = proxy.GetXMLGroup()
        return PXM.GetProxyName(group, proxy)

    def get_proxy_from_name(self, name=None):
        proxy = self.active_source
        if name is None:
            return proxy
        name = self.match_name(name, self.list_existing_proxies())
        if name is not None:
            proxy = simple.FindSource(name) or proxy

        return proxy

    @property
    def active_view(self):
        return simple.GetActiveView()

    @property
    def active_source(self):
        return simple.GetActiveSource()

    @property
    def active_representation(self):
        proxy = self.active_source
        if proxy is None:
            return None

        return simple.GetRepresentation(proxy, view=self.active_view)

    def match_name(self, name, values):
        matching = {}
        for n in values:
            matching[n.replace(" ", "").lower()] = n

        safe_name = name.replace(" ", "").lower()
        return matching.get(safe_name)

    def get_representation(self, proxy):
        return simple.GetRepresentation(proxy, view=self.active_view)

    @property
    def mcp(self):
        return {
            "name": "ParaView LLM Controller",
            "instructions": """
                This server provides control into a ParaView visualization application
                so you can control and query the data processing and visualization.
            """,
            "tools": [
                self.create,
                self.list_properties,
                self.list_compatible_filters,
                self.update_integer_property,
                self.update_float_property,
                self.update_list_property,
                self.activate_proxy,
                self.reset_camera,
                self.focus_on,
                self.update_color,
                self.update_representation,
                self.rename,
                self.show_or_hide,
            ],
            "resources": {
                "resource://sources": self.list_available_sources,
                "resource://filters": self.list_available_filters,
                "resource://proxies": self.list_existing_proxies,
                "resource://fields": self.available_fields,
            },
        }

    def list_available_sources(self) -> dict:
        """
        Provides the list of sources available to ParaView
        for loading and injecting data to your visualization.

        This will return a dictionary where the key is the name of the source and the value is its description.
        This is useful to identify which source you might be looking for in order to load your data.
        """
        result = {}
        for key in dir(servermanager.sources):
            result[key] = getattr(servermanager.sources, key).__doc__

        return result

    def list_available_filters(self) -> dict:
        """
        Provides the list of filters available inside ParaView
        to process or analyse your data.

        This will return a dictionary where the key is the name of the filter and the value its description.
        This is useful to identify which filter you are looking for in order to perform a given operation on your data.
        """
        result = {}
        for key in dir(servermanager.filters):
            result[key] = getattr(servermanager.filters, key).__doc__

        return result

    def list_compatible_filters(self, proxy_name: str | None = None) -> dict:
        """
        List filters that can accept the specified proxy (or active proxy) as input.

        This checks ParaView's input domain validation to determine compatibility.

        Args:
            proxy_name: Name of proxy to check. If None, uses active source.

        Returns:
            dict with 'proxy' and 'compatible_filters' (names of filters that accept this input)
        """
        proxy = self.get_proxy_from_name(proxy_name)
        if proxy is None:
            return {"error": "No proxy specified or active"}

        # Map Python names to XML names (ParaView internal names differ)
        filter_xml_map = {
            "Slice": "Cut",
            "Clip": "Clip",
            "Contour": "Contour",
            "StreamTracer": "StreamTracer",
            "Glyph": "Glyph",
            "Calculator": "Calculator",
            "Gradient": "Gradient",
            "Threshold": "Threshold",
            "ExtractSurface": "DataSetSurfaceFilter",
            "IntegrateVariables": "IntegrateAttributes",
            "PlotOverLine": "ProbeLine",
            "CellDatatoPointData": "CellDataToPointData",
            "PointDatatoCellData": "PointDataToCellData",
            "Transform": "Transform",
            "Warp": "WarpByScalar",
            "WarpByVector": "WarpVector",
            "MergeBlocks": "MergeBlocks",
            "ExtractBlock": "ExtractBlock",
        }

        pxm = servermanager.ProxyManager()
        compatible = []

        for py_name, xml_name in filter_xml_map.items():
            proto = pxm.GetPrototypeProxy("filters", xml_name)
            if not proto:
                continue
            inp = proto.GetProperty("Input")
            if not inp:
                continue
            try:
                inp.SetInputConnection(0, proxy.SMProxy, 0)
                if inp.IsInDomains() == 1:
                    compatible.append(py_name)
            except Exception:
                pass
            finally:
                # Prototypes are shared; leave them without an input.
                inp.RemoveAllProxies()

        return {
            "proxy": self.get_proxy_name(proxy),
            "compatible_filters": compatible,
        }

    def create(self, proxy_name: str) -> str:
        """
        Add or create a new source or filter into ParaView using one of the available sources or filters.
        """
        sources = self.list_available_sources()
        filters = self.list_available_filters()

        name = self.match_name(proxy_name, list(sources.keys()))
        if name:
            getattr(simple, name)()
            self.pipeline_changed()
            simple.Show()
            self.reset_camera()
            return f"Created the {name} from ParaView sources"

        name = self.match_name(proxy_name, list(filters.keys()))
        if name in filters:
            getattr(simple, name)()
            self.pipeline_changed()
            simple.Show()
            self.reset_camera()
            return f"Created the {name} from ParaView filters"

        return f"The proxy {proxy_name} is not something that can be added or created inside ParaView."

    def list_properties(self, proxy_name: str | None) -> dict | str:
        """
        Return the list of property names available for the activated filter or source along with its current value.
        """
        proxy = self.get_proxy_from_name(proxy_name)
        if proxy is None:
            return "Please select a source or filter first."

        result = {}
        for n in proxy.ListProperties():
            with suppress(AttributeError):
                v = getattr(proxy, n)
                if hasattr(v, "GetData"):
                    v = v.GetData()

                if hasattr(v, "IsA"):
                    name = self.get_proxy_name(v)
                    v = v.GetXMLLabel() if name is None else name

                result[n] = v

        return result

    def update_integer_property(
        self, property_name: str, property_value: int, proxy_name: str | None = None
    ) -> str | None:
        """
        Update an integer based property using its given name and value using the currently active proxy.
        If the proxy name is not provided, the active proxy will be used.
        """
        proxy = self.get_proxy_from_name(proxy_name)
        if proxy is None:
            return "Please select a source or filter first."

        name = self.match_name(property_name, proxy.ListProperties())
        if name is None:
            return f"Could not find {property_name} inside available properties {proxy.ListProperties()}"

        try:
            setattr(proxy, name, property_value)
            self.render()
            return f"Updated {name} to {property_value}"
        except Exception as e:
            return str(e)

    def update_float_property(
        self, property_name: str, property_value: float, proxy_name: str | None = None
    ) -> str | None:
        """
        Update a floating point based property using its given name and value using the currently active proxy.
        If the proxy name is not provided, the active proxy will be used.
        """
        proxy = self.get_proxy_from_name(proxy_name)
        if proxy is None:
            return "Please select a source or filter first."

        name = self.match_name(property_name, proxy.ListProperties())
        if name is None:
            return f"Could not find {property_name} inside available properties {proxy.ListProperties()}"

        try:
            setattr(proxy, name, property_value)
            self.render()
            return f"Updated {name} to {property_value}"
        except Exception as e:
            return str(e)

    def update_list_property(
        self,
        property_name: str,
        property_value: list[float],
        proxy_name: str | None = None,
    ) -> str | None:
        """
        Set an array property, such as contour values, to a complete list of values.
        If the proxy name is not provided, the active proxy will be used.

        Each call replaces the whole list. To set several values, pass all of them
        in one call (for example Isosurfaces = [5, 10, 20]); separate calls with one
        value each leave only the last value.
        """
        proxy = self.get_proxy_from_name(proxy_name)
        if proxy is None:
            return "Please select a source or filter first."

        name = self.match_name(property_name, proxy.ListProperties())
        if name is None:
            return f"Could not find {property_name} inside available properties {proxy.ListProperties()}"

        try:
            setattr(proxy, name, property_value)
            self.render()
            return f"Updated {name} to {property_value}"
        except Exception as e:
            return str(e)

    def list_existing_proxies(self):
        """Return the list of names of  proxies that you can be activated"""
        proxies = PXM.GetProxiesInGroup("sources")
        return [key[0] for key in proxies]

    def activate_proxy(self, proxy_name: str) -> str:
        """Activate a proxy from its name so you can edit or update its properties."""
        name = self.match_name(proxy_name, self.list_existing_proxies())
        if name is None:
            return f"Could not find {proxy_name} inside the ParaView pipeline. The available options are {self.list_existing_proxies()}"

        proxy_to_activate = simple.FindSource(name)
        if proxy_to_activate:
            self.update_active(proxy_to_activate)
            return f"Activated {name}"

        self.update_active(None)
        return "Set the activated proxy to None"

    def reset_camera(self) -> str:
        """Reset the camera so everything in the view will become visible."""
        self.app.reset_camera()
        return "re-center the visualization by resetting the camera"

    def focus_on(self, proxy_name: str) -> str:
        """
        Focus the camera and visualization to a given proxy name that is part of the pipeline.
        This will also update the center of rotation to the center of that selected object.
        """
        name = self.match_name(proxy_name, self.list_existing_proxies())
        if name is None:
            return f"Could not find {proxy_name} inside the ParaView pipeline. The available options are {self.list_existing_proxies()}"

        proxy_to_activate = simple.FindSource(name)
        if proxy_to_activate:
            view = simple.GetActiveView()
            bounds = proxy_to_activate.GetDataInformation().GetBounds()
            view.ResetCamera(*bounds, False, 0.9)
            view.CenterOfRotation = [
                0.5 * (bounds[0] + bounds[1]),
                0.5 * (bounds[2] + bounds[3]),
                0.5 * (bounds[4] + bounds[5]),
            ]
            self.render()
            return f"re-center the visualization to {name}"

        return self.reset_camera()

    def available_fields(self) -> dict:
        """
        List all the fields available on the current proxy.
        The returned structure provide the name of the field as key and its location as value.
        """
        proxy = self.active_source

        if proxy is None:
            return {}

        results = {}
        location = "POINTS"
        for location in ["CELLS", "POINTS"]:
            data_info = (
                proxy.GetPointDataInformation()
                if location == "POINTS"
                else proxy.GetCellDataInformation()
            )
            for i in range(data_info.GetNumberOfArrays()):
                name = data_info.GetArray(i).GetName()
                results[name] = location

        return results

    def update_color(
        self,
        proxy_name: str | None = None,
        field_name: str | None = None,
        rgb: list[float] | None = None,
    ) -> str:
        """
        Set the color to a proxy.

        If the proxy name is not provided, the active proxy will be used.
        The color can either be a field on the proxy or an actual color.
        When an actual color is provided, we expect the rgb value as 3 floating points between 0 and 1.
        The LLM should convert color names like 'red', 'green', 'blue' to the floating points value for rgb before calling this tool.
        When a field name is provided instead of a color, the field_name parameter of this tool should be used instead of the rgb one.
        """

        print("update_color =>", f"'{proxy_name=}'", f"'{field_name=}'", f"'{rgb=}'")
        active_source = self.active_source
        if proxy_name is not None:
            self.activate_proxy(proxy_name)
            if self.active_source is None:
                proxy_name = "the active proxy"
                self.update_active(active_source)
        else:
            proxy_name = "the active proxy"

        rep = self.active_representation
        if rep is None:
            return "Please create or activate a proxy before changing its color using a field name or color name"

        if rgb is None and field_name is None:
            return "Please provide either a color or a field name to color by."

        if rgb is not None and field_name is not None:
            return "Please provide either a color or a field name to color by but not both at the same time."

        if rgb is not None:
            rep.Set(
                AmbientColor=rgb,
                DiffuseColor=rgb,
            )
            self.render()
            return f"updated the color of {proxy_name} to the color {rgb}"

        if field_name is not None:
            field_mapping = self.available_fields()
            valid_name = self.match_name(field_name, field_mapping.keys())
            if valid_name is None:
                return f"Could not find field {field_name} in {list(field_mapping)}"

            # Hide every scalar bar first so the previous field's bar does not linger.
            view = simple.GetActiveView()
            if view:
                for src in simple.GetSources().values():
                    try:
                        disp = simple.GetDisplayProperties(src, view)
                        if disp and getattr(disp, "LookupTable", None):
                            sb = simple.GetScalarBar(disp.LookupTable, view)
                            if sb:
                                sb.Visibility = 0
                    except Exception:
                        pass

            simple.ColorBy(rep, (field_mapping[valid_name], valid_name))
            rep.RescaleTransferFunctionToDataRange(True, False)
            if view:
                rep.SetScalarBarVisibility(view, True)

            self.render()
            return f"updated the color of {proxy_name} to the field {field_name}"

        return "Not possible"

    def update_representation(
        self, representation_type: str, proxy_name: str | None = None
    ) -> str:
        """
        Update the representation of a proxy by providing its name and new representation type.
        If the proxy name is not provided, the active proxy will be used.
        The available set of representation types are: '3D Glyphs', 'Feature Edges', 'Outline', 'Point Gaussian', 'Points', 'Surface', 'Surface LIC', 'Surface With Edges', 'Wireframe'
        """
        allowed_reps = [
            "3D Glyphs",
            "Feature Edges",
            "Outline",
            "Point Gaussian",
            "Points",
            "Surface",
            "Surface LIC",
            "Surface With Edges",
            "Wireframe",
        ]
        valid_rep_type = self.match_name(representation_type, allowed_reps)
        if valid_rep_type is None:
            return f"The representation type '{representation_type}' is not valid. Please choose one among those {allowed_reps}"

        proxy = self.get_proxy_from_name(proxy_name)
        if proxy is None:
            return f"Could not find a proxy with name {proxy_name}"
        rep = self.get_representation(proxy)

        if rep is None:
            return "Please create or activate a proxy before changing its representation type"

        rep.SetRepresentationType(valid_rep_type)
        self.render()
        name = self.get_proxy_name(proxy)
        return f"Change the representation of {name} to {valid_rep_type}"

    def rename(self, new_name: str, old_name: str | None = None) -> str:
        """Rename a proxy by proving its new name. Optionally you can provide its original name."""
        print(f"rename '{old_name}' => '{new_name}")
        proxy = self.get_proxy_from_name(old_name)
        if proxy is None:
            return "Could not find the proxy to rename"

        if new_name is None:
            return "You forgot to provide the new name of the proxy"

        name = self.get_proxy_name(proxy)
        proxy.Rename(new_name)
        self.pipeline_changed()
        return f"renamed proxy {name} to {new_name}"

    def show_or_hide(self, action: str, proxy_name: str | None) -> str:
        """
        Update the visibility of a proxy in the pipeline by either asking to show or hide it by its name.
        If a name is not provided, we will perform the action on the active proxy.
        The value set to the action parameter must only be 'hide' or 'show'.
        """
        print(f"show_or_hide '{action}' on '{proxy_name}'")
        # Look the proxy up without activating it: activation makes the app fetch a
        # representation, which fails for sources that cannot be shown in this view.
        proxy = self.active_source
        if proxy_name is not None:
            match = self.match_name(proxy_name, self.list_existing_proxies())
            if match is None:
                return f"Could not find {proxy_name} inside the ParaView pipeline. The available options are {self.list_existing_proxies()}"
            proxy = simple.FindSource(match)

        if proxy is None:
            return "Could not find a proxy to show or hide"

        name = self.get_proxy_name(proxy)

        if action == "hide":
            simple.Hide(proxy, self.active_view)
            self.pipeline_changed()
            self.render()

            return f"Hide the proxy {name}"

        if action == "show":
            try:
                simple.Show(proxy, self.active_view)
            except RuntimeError as e:
                return f"{name} cannot be shown in this view: {e}"
            self.pipeline_changed()
            self.render()

            return f"Show the proxy {name}"

        return f"I was planning to update the visibility of a representation but I don't know what you mean by {action}"
