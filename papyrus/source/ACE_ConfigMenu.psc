Scriptname ACE_ConfigMenu extends SKI_ConfigBase
{Menu de configuration SkyUI. Le contrôleur n'en dépend pas : sans SkyUI, les réglages par défaut s'appliquent.}

ACE_MerchantController Property Merchants Auto

String Property PERCENT = "{0} %" AutoReadOnly
Int Property MAX_SPECIALITIES = 12 AutoReadOnly

Int _quantity
Int _import
Int _fine
Int _restock
Int[] _types
Bool _changed

Int Function GetVersion()
	Return 1
EndFunction

Event OnConfigInit()
	Pages = new String[2]
	Pages[0] = "$ACE_PageShelves"
	Pages[1] = "$ACE_PageTerroir"
EndEvent

Event OnPageReset(String a_page)
	SetCursorFillMode(TOP_TO_BOTTOM)
	If a_page == Pages[1]
		ShowTerroir()
	Else
		ShowShelves()
	EndIf
EndEvent

Event OnConfigClose()
	If _changed
		_changed = False
		Merchants.Invalidate()
	EndIf
EndEvent

Function ShowShelves()
	AddHeaderOption("$ACE_HeaderStock")
	_quantity = AddMenuOption("$ACE_Quantity", QuantityLabel(Merchants.Quantity.GetValueInt()))
	_import = AddSliderOption("$ACE_Import", Merchants.Imported.GetValue(), PERCENT)
	_fine = AddSliderOption("$ACE_Fine", Merchants.Fine.GetValue(), PERCENT)
	_restock = AddTextOption("$ACE_Restock", "$ACE_RestockGo")

	SetCursorPosition(1)
	AddHeaderOption("$ACE_HeaderTypes")
	_types = new Int[16]
	Int i = 0
	While i < ACE_Assortment.TypeCount()
		_types[i] = AddToggleOption("$ACE_Type_" + ACE_Assortment.TypeId(i), Merchants.IsOpen(i))
		i += 1
	EndWhile
EndFunction

Function ShowTerroir()
	Int hold = Merchants.CurrentHold()
	AddHeaderOption("$ACE_HeaderRegion")
	If hold < 0
		AddTextOption("$ACE_NoRegion", "")
	Else
		AddTextOption("$ACE_Region", Merchants.HoldLocations.GetAt(hold).GetName())
	EndIf
	AddTextOption("$ACE_ForeignMerchants", Merchants.CountForeign() as String)

	SetCursorPosition(1)
	AddHeaderOption("$ACE_HeaderSpecialities")
	If hold >= 0
		FormList cheeses = Merchants.Terroirs.GetAt(hold) as FormList
		Int i = 0
		While i < cheeses.GetSize() && i < MAX_SPECIALITIES
			AddTextOption(cheeses.GetAt(i).GetName(), "")
			i += 1
		EndWhile
	EndIf
EndFunction

Event OnOptionHighlight(Int a_option)
	If a_option == _quantity
		SetInfoText("$ACE_QuantityInfo")
	ElseIf a_option == _import
		SetInfoText("$ACE_ImportInfo")
	ElseIf a_option == _fine
		SetInfoText("$ACE_FineInfo")
	ElseIf a_option == _restock
		SetInfoText("$ACE_RestockInfo")
	ElseIf _types.Find(a_option) >= 0
		SetInfoText("$ACE_TypeInfo")
	EndIf
EndEvent

Event OnOptionSelect(Int a_option)
	Int type = _types.Find(a_option)
	If a_option == _restock
		_changed = True
		SetTextOptionValue(_restock, "$ACE_RestockDone")
	ElseIf type >= 0
		SetTypeOpen(type, !Merchants.IsOpen(type))
	EndIf
EndEvent

Event OnOptionDefault(Int a_option)
	Int type = _types.Find(a_option)
	If a_option == _quantity
		SetQuantity(ACE_Assortment.DefaultQuantity())
	ElseIf a_option == _import || a_option == _fine
		OnOptionSliderAccept(a_option, DefaultShare(a_option))
	ElseIf type >= 0
		SetTypeOpen(type, True)
	EndIf
EndEvent

Event OnOptionMenuOpen(Int a_option)
	String[] labels = new String[5]
	Int i = 0
	While i < labels.Length
		labels[i] = QuantityLabel(i)
		i += 1
	EndWhile
	SetMenuDialogOptions(labels)
	SetMenuDialogStartIndex(Merchants.Quantity.GetValueInt())
	SetMenuDialogDefaultIndex(ACE_Assortment.DefaultQuantity())
EndEvent

Event OnOptionMenuAccept(Int a_option, Int a_index)
	If a_index >= 0
		SetQuantity(a_index)
	EndIf
EndEvent

Event OnOptionSliderOpen(Int a_option)
	SetSliderDialogRange(0.0, 100.0)
	SetSliderDialogInterval(5.0)
	SetSliderDialogStartValue(Share(a_option).GetValue())
	SetSliderDialogDefaultValue(DefaultShare(a_option))
EndEvent

Event OnOptionSliderAccept(Int a_option, Float a_value)
	Share(a_option).SetValue(a_value)
	SetSliderOptionValue(a_option, a_value, PERCENT)
	_changed = True
EndEvent

Function SetQuantity(Int aiLevel)
	Merchants.Quantity.SetValueInt(aiLevel)
	SetMenuOptionValue(_quantity, QuantityLabel(aiLevel))
	_changed = True
EndFunction

Function SetTypeOpen(Int aiType, Bool abOpen)
	Merchants.SetOpen(aiType, abOpen)
	SetToggleOptionValue(_types[aiType], abOpen)
	_changed = True
EndFunction

GlobalVariable Function Share(Int aiOption)
	If aiOption == _import
		Return Merchants.Imported
	EndIf
	Return Merchants.Fine
EndFunction

Float Function DefaultShare(Int aiOption)
	If aiOption == _import
		Return ACE_Assortment.DefaultImport() as Float
	EndIf
	Return ACE_Assortment.DefaultFine() as Float
EndFunction

String Function QuantityLabel(Int aiLevel)
	Return "$ACE_Quantity_" + aiLevel
EndFunction
