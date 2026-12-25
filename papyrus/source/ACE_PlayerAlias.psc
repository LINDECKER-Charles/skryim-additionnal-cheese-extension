Scriptname ACE_PlayerAlias extends ReferenceAlias
{Avertit le contrôleur des chargements de partie et des voyages du joueur.}

Event OnPlayerLoadGame()
	(GetOwningQuest() as ACE_MerchantController).Refresh()
EndEvent

Event OnLocationChange(Location akOldLoc, Location akNewLoc)
	(GetOwningQuest() as ACE_MerchantController).OnPlayerTravel()
EndEvent
