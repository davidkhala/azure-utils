from dataclasses import dataclass
from time import sleep
from typing import Iterable

from azure.core.exceptions import ResourceNotFoundError, ResourceExistsError, HttpResponseError
from azure.mgmt.monitor import MonitorManagementClient
from azure.mgmt.monitorworkspaces import MonitorWorkspacesMgmtClient
from azure.mgmt.monitorworkspaces.models import AzureMonitorWorkspaceResource, ResourceProvisioningState
from azure.mgmt.monitorworkspaces.operations import AzureMonitorWorkspacesOperations

from davidkhala.azure import TokenCredential
from davidkhala.azure.monitor import AbstractResource


class Management:
    def __init__(self, credential: TokenCredential, subscription_id: str):
        self.client = MonitorManagementClient(credential, subscription_id)
        self.workspaces_client = MonitorWorkspacesMgmtClient(credential, subscription_id)

    @property
    def dce(self):
        return self.client.data_collection_endpoints

    @property
    def dcr(self):
        return self.client.data_collection_rules

    @property
    def workspace(self):
        return Workspace(self.workspaces_client.azure_monitor_workspaces)


class Workspace:
    """
    Azure Monitor workspace
    """

    @dataclass
    class Resource(AbstractResource):
        data_collection_rule: str
        data_collection_endpoint: str
        state: ResourceProvisioningState | str  # one of ["Creating", "Succeeded", "Deleting","Failed", and "Canceled"]

        def from_resource(self, resource: AzureMonitorWorkspaceResource):
            super().from_resource(resource)
            assert resource.properties is not None, f"{resource} missing .properties"
            settings = resource.properties.default_ingestion_settings
            assert settings is not None, f"{resource} missing .properties.default_ingestion_settings"
            self.data_collection_rule = settings.data_collection_rule_resource_id
            self.data_collection_endpoint = settings.data_collection_endpoint_resource_id
            self.state = resource.properties.provisioning_state
            self.immutable_id = resource.properties.account_id
            return self

        def default_dcr(self, client: MonitorManagementClient):
            """
            The managed DCR.
            Permission denied from any change attempt
            :param client:
            :return: DCR.Resource
            """
            from davidkhala.azure.monitor.dcr import DCR
            control = DCR(client.data_collection_rules)
            got = control.get_by_id(self.data_collection_rule)
            assert got.stream_declarations is None
            return got

    def __init__(self, azure_monitor_workspaces: AzureMonitorWorkspacesOperations):
        self.azure_monitor_workspaces = azure_monitor_workspaces

    def list(self) -> Iterable[AzureMonitorWorkspaceResource]:
        return self.azure_monitor_workspaces.list_by_subscription()

    def create(self, resource_group_name: str, name: str, location="East Asia") -> Resource:
        r = self.get(resource_group_name, name)
        if r:
            if r.state == ResourceProvisioningState.SUCCEEDED:
                return r
            else:
                self.wait_until_gone(resource_group_name, name)

        while True:

            try:
                r = self.azure_monitor_workspaces.create_or_update(
                    resource_group_name, name,
                    AzureMonitorWorkspaceResource(location=location)
                )
                break
            except ResourceExistsError as e:
                if e.message in [
                    "There is a Create operation currently running on this Monitoring account",
                    "Monitoring account has been modified before operation completed"
                ]:
                    sleep(1)
                else:
                    raise
            except HttpResponseError as e:
                if 'Code: InconsistentState' in str(e):
                    sleep(30)
                else:
                    raise

        wrapped = Workspace.Resource(*[None] * 8).from_resource(r)
        assert wrapped.state == ResourceProvisioningState.SUCCEEDED
        return wrapped

    def get(self, resource_group_name: str, name: str) -> Resource | None:
        try:
            r = self.azure_monitor_workspaces.get(resource_group_name, name)
            return Workspace.Resource(*[None] * 8).from_resource(r)
        except ResourceNotFoundError:
            return None

    def delete_async(self, resource_group_name: str, name: str):
        return self.azure_monitor_workspaces.begin_delete(resource_group_name, name)

    def wait_until_gone(self, resource_group_name: str, name: str):
        r = self.get(resource_group_name, name)
        while r is not None:
            assert r.state == "Deleting", f"expected Deleting, but got {r.state}"
            sleep(1)
            r = self.get(resource_group_name, name)

    def delete(self, resource_group_name: str, name: str):
        promise = self.delete_async(resource_group_name, name)
        assert promise.result() is None
