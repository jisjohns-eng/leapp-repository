from leapp.actors import Actor
from leapp.libraries.actor import removekerneloptsfromgrubenv
from leapp.models import InstalledTargetKernelInfo
from leapp.tags import FinalizationPhaseTag, IPUWorkflowTag


class RemoveKerneloptsFromGrubenv(Actor):
    """
    Remove the obsolete kernelopts variable from the GRUB2 environment file.

    On RHEL 8 the default kernel command line arguments are stored in the
    kernelopts variable of the GRUB2 environment file (grubenv). RHEL 9 and
    later use the /etc/kernel/cmdline file instead, so the stale kernelopts
    variable is not used by the target system anymore. Keeping it in place
    confuses customers who review their boot configuration, so it is removed
    during the upgrade.
    """

    name = 'remove_kernelopts_from_grubenv'
    consumes = (InstalledTargetKernelInfo,)
    produces = ()
    tags = (IPUWorkflowTag, FinalizationPhaseTag)

    def process(self):
        removekerneloptsfromgrubenv.process()
