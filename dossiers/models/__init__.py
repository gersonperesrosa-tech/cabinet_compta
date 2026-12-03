"""Modèles de l'app dossiers, rangés par domaine.

Tout est réexporté ici : « from dossiers.models import X ».
L'ordre des imports compte : Client doit venir avant « notifications »,
qui importe paie.models, lequel importe dossiers.models.Client.
"""

from django.contrib.auth.models import User

from .clients import (  # isort: skip
    Client,
)
from .suivi_comptable import (  # isort: skip
    SuiviComptable,
)
from .tva import (  # isort: skip
    TVAAnnee,
    TVAModule,
    TVAClientAnnee,
    TVADeclaration,
)
from .fiscal import (  # isort: skip
    ModuleFiscal,
    AnneeFiscale,
    ClientModuleFiscal,
    URSSAFMensuelle,
    URSSAFTrimestrielle,
    ISDeclaration,
    CFEDeclaration,
    CVAEDeclaration,
    TVSDeclaration,
    TVSVehicule,
    DESDEBDeclaration,
    DividendesDeclaration,
    DPDeclaration,
)
from .notes import (  # isort: skip
    NoteTag,
    NoteCategorie,
    ClientNote,
    UserNoteCategorie,
    UserNote,
)
from .todo import (  # isort: skip
    Todo,
    SubTask,
)
from .notifications import (  # isort: skip
    NotificationPaie,
    NotificationPaieLu,
    NotificationEmail,
    EmailLog,
)
from .seuils import (  # isort: skip
    SeuilFiscal,
)
from .audit import (  # isort: skip
    AuditLog,
)

__all__ = [
    "User",
    "Client",
    "SuiviComptable",
    "TVAAnnee",
    "TVAModule",
    "TVAClientAnnee",
    "TVADeclaration",
    "ModuleFiscal",
    "AnneeFiscale",
    "ClientModuleFiscal",
    "URSSAFMensuelle",
    "URSSAFTrimestrielle",
    "ISDeclaration",
    "CFEDeclaration",
    "CVAEDeclaration",
    "TVSDeclaration",
    "TVSVehicule",
    "DESDEBDeclaration",
    "DividendesDeclaration",
    "DPDeclaration",
    "NoteTag",
    "NoteCategorie",
    "ClientNote",
    "UserNoteCategorie",
    "UserNote",
    "Todo",
    "SubTask",
    "NotificationPaie",
    "NotificationPaieLu",
    "NotificationEmail",
    "EmailLog",
    "SeuilFiscal",
    "AuditLog",
]
