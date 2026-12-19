<?xml version='1.0' encoding='utf-8'?>
<SCL xmlns="http://www.iec.ch/61850/2003/SCL" version="2007" revision="B">
  <Header id="grid-protection-sim" version="1" revision="A" toolID="gridprot.comms.scl" nameStructure="IEDName" />
  <Communication>
    <SubNetwork name="StationBus" type="8-MMS">
      <ConnectedAP iedName="IED_L45_B4" apName="AP1">
        <Address>
          <P type="IP">127.0.0.1</P>
          <P type="OSI-TSEL">0001</P>
        </Address>
        <GSE ldInst="PROT" cbName="gcbTrip">
          <Address>
            <P type="MAC-Address">01-0C-CD-01-00-00</P>
            <P type="APPID">3000</P>
            <P type="VLAN-PRIORITY">4</P>
            <P type="VLAN-ID">000</P>
          </Address>
          <MinTime unit="s" multiplier="m">2</MinTime>
          <MaxTime unit="s" multiplier="m">1000</MaxTime>
        </GSE>
      </ConnectedAP>
      <ConnectedAP iedName="IED_L45_B5" apName="AP1">
        <Address>
          <P type="IP">127.0.0.1</P>
          <P type="OSI-TSEL">0001</P>
        </Address>
        <GSE ldInst="PROT" cbName="gcbTrip">
          <Address>
            <P type="MAC-Address">01-0C-CD-01-00-01</P>
            <P type="APPID">3001</P>
            <P type="VLAN-PRIORITY">4</P>
            <P type="VLAN-ID">000</P>
          </Address>
          <MinTime unit="s" multiplier="m">2</MinTime>
          <MaxTime unit="s" multiplier="m">1000</MaxTime>
        </GSE>
      </ConnectedAP>
      <ConnectedAP iedName="IED_L46_B4" apName="AP1">
        <Address>
          <P type="IP">127.0.0.1</P>
          <P type="OSI-TSEL">0001</P>
        </Address>
        <GSE ldInst="PROT" cbName="gcbTrip">
          <Address>
            <P type="MAC-Address">01-0C-CD-01-00-02</P>
            <P type="APPID">3002</P>
            <P type="VLAN-PRIORITY">4</P>
            <P type="VLAN-ID">000</P>
          </Address>
          <MinTime unit="s" multiplier="m">2</MinTime>
          <MaxTime unit="s" multiplier="m">1000</MaxTime>
        </GSE>
      </ConnectedAP>
      <ConnectedAP iedName="IED_L46_B6" apName="AP1">
        <Address>
          <P type="IP">127.0.0.1</P>
          <P type="OSI-TSEL">0001</P>
        </Address>
        <GSE ldInst="PROT" cbName="gcbTrip">
          <Address>
            <P type="MAC-Address">01-0C-CD-01-00-03</P>
            <P type="APPID">3003</P>
            <P type="VLAN-PRIORITY">4</P>
            <P type="VLAN-ID">000</P>
          </Address>
          <MinTime unit="s" multiplier="m">2</MinTime>
          <MaxTime unit="s" multiplier="m">1000</MaxTime>
        </GSE>
      </ConnectedAP>
      <ConnectedAP iedName="IED_L57_B5" apName="AP1">
        <Address>
          <P type="IP">127.0.0.1</P>
          <P type="OSI-TSEL">0001</P>
        </Address>
        <GSE ldInst="PROT" cbName="gcbTrip">
          <Address>
            <P type="MAC-Address">01-0C-CD-01-00-04</P>
            <P type="APPID">3004</P>
            <P type="VLAN-PRIORITY">4</P>
            <P type="VLAN-ID">000</P>
          </Address>
          <MinTime unit="s" multiplier="m">2</MinTime>
          <MaxTime unit="s" multiplier="m">1000</MaxTime>
        </GSE>
      </ConnectedAP>
      <ConnectedAP iedName="IED_L57_B7" apName="AP1">
        <Address>
          <P type="IP">127.0.0.1</P>
          <P type="OSI-TSEL">0001</P>
        </Address>
        <GSE ldInst="PROT" cbName="gcbTrip">
          <Address>
            <P type="MAC-Address">01-0C-CD-01-00-05</P>
            <P type="APPID">3005</P>
            <P type="VLAN-PRIORITY">4</P>
            <P type="VLAN-ID">000</P>
          </Address>
          <MinTime unit="s" multiplier="m">2</MinTime>
          <MaxTime unit="s" multiplier="m">1000</MaxTime>
        </GSE>
      </ConnectedAP>
      <ConnectedAP iedName="IED_L69_B6" apName="AP1">
        <Address>
          <P type="IP">127.0.0.1</P>
          <P type="OSI-TSEL">0001</P>
        </Address>
        <GSE ldInst="PROT" cbName="gcbTrip">
          <Address>
            <P type="MAC-Address">01-0C-CD-01-00-06</P>
            <P type="APPID">3006</P>
            <P type="VLAN-PRIORITY">4</P>
            <P type="VLAN-ID">000</P>
          </Address>
          <MinTime unit="s" multiplier="m">2</MinTime>
          <MaxTime unit="s" multiplier="m">1000</MaxTime>
        </GSE>
      </ConnectedAP>
      <ConnectedAP iedName="IED_L69_B9" apName="AP1">
        <Address>
          <P type="IP">127.0.0.1</P>
          <P type="OSI-TSEL">0001</P>
        </Address>
        <GSE ldInst="PROT" cbName="gcbTrip">
          <Address>
            <P type="MAC-Address">01-0C-CD-01-00-07</P>
            <P type="APPID">3007</P>
            <P type="VLAN-PRIORITY">4</P>
            <P type="VLAN-ID">000</P>
          </Address>
          <MinTime unit="s" multiplier="m">2</MinTime>
          <MaxTime unit="s" multiplier="m">1000</MaxTime>
        </GSE>
      </ConnectedAP>
      <ConnectedAP iedName="IED_L78_B7" apName="AP1">
        <Address>
          <P type="IP">127.0.0.1</P>
          <P type="OSI-TSEL">0001</P>
        </Address>
        <GSE ldInst="PROT" cbName="gcbTrip">
          <Address>
            <P type="MAC-Address">01-0C-CD-01-00-08</P>
            <P type="APPID">3008</P>
            <P type="VLAN-PRIORITY">4</P>
            <P type="VLAN-ID">000</P>
          </Address>
          <MinTime unit="s" multiplier="m">2</MinTime>
          <MaxTime unit="s" multiplier="m">1000</MaxTime>
        </GSE>
      </ConnectedAP>
      <ConnectedAP iedName="IED_L78_B8" apName="AP1">
        <Address>
          <P type="IP">127.0.0.1</P>
          <P type="OSI-TSEL">0001</P>
        </Address>
        <GSE ldInst="PROT" cbName="gcbTrip">
          <Address>
            <P type="MAC-Address">01-0C-CD-01-00-09</P>
            <P type="APPID">3009</P>
            <P type="VLAN-PRIORITY">4</P>
            <P type="VLAN-ID">000</P>
          </Address>
          <MinTime unit="s" multiplier="m">2</MinTime>
          <MaxTime unit="s" multiplier="m">1000</MaxTime>
        </GSE>
      </ConnectedAP>
      <ConnectedAP iedName="IED_L89_B8" apName="AP1">
        <Address>
          <P type="IP">127.0.0.1</P>
          <P type="OSI-TSEL">0001</P>
        </Address>
        <GSE ldInst="PROT" cbName="gcbTrip">
          <Address>
            <P type="MAC-Address">01-0C-CD-01-00-0A</P>
            <P type="APPID">300A</P>
            <P type="VLAN-PRIORITY">4</P>
            <P type="VLAN-ID">000</P>
          </Address>
          <MinTime unit="s" multiplier="m">2</MinTime>
          <MaxTime unit="s" multiplier="m">1000</MaxTime>
        </GSE>
      </ConnectedAP>
      <ConnectedAP iedName="IED_L89_B9" apName="AP1">
        <Address>
          <P type="IP">127.0.0.1</P>
          <P type="OSI-TSEL">0001</P>
        </Address>
        <GSE ldInst="PROT" cbName="gcbTrip">
          <Address>
            <P type="MAC-Address">01-0C-CD-01-00-0B</P>
            <P type="APPID">300B</P>
            <P type="VLAN-PRIORITY">4</P>
            <P type="VLAN-ID">000</P>
          </Address>
          <MinTime unit="s" multiplier="m">2</MinTime>
          <MaxTime unit="s" multiplier="m">1000</MaxTime>
        </GSE>
      </ConnectedAP>
      <ConnectedAP iedName="IED_UV_B5" apName="AP1">
        <Address>
          <P type="IP">127.0.0.1</P>
          <P type="OSI-TSEL">0001</P>
        </Address>
      </ConnectedAP>
      <ConnectedAP iedName="STATCOM_B5" apName="AP1">
        <Address>
          <P type="IP">127.0.0.1</P>
          <P type="OSI-TSEL">0001</P>
        </Address>
      </ConnectedAP>
    </SubNetwork>
  </Communication>
  <IED name="IED_L45_B4" manufacturer="gridprot (simulation)" type="SimIED" configVersion="1">
    <AccessPoint name="AP1">
      <Server>
        <Authentication />
        <LDevice inst="PROT">
          <LN0 lnClass="LLN0" inst="" lnType="LLN0_Mod_Beh_Health">
            <DataSet name="dsTrip">
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="q" fc="ST" />
            </DataSet>
            <GSEControl name="gcbTrip" datSet="dsTrip" appID="IED_L45_B4" confRev="1" type="GOOSE" />
            <Inputs>
              <ExtRef iedName="IED_L45_B5" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L45_B5" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L46_B4" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L46_B4" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
            </Inputs>
          </LN0>
          <LN prefix="" lnClass="LPHD" inst="1" lnType="LPHD_PhyHealth" />
          <LN prefix="" lnClass="PDIS" inst="1" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PDIS" inst="2" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PSCH" inst="1" lnType="PSCH_ProTx_ProRx_Op" />
          <LN prefix="" lnClass="PTOC" inst="1" lnType="PTOC_Str_Op" />
          <LN prefix="" lnClass="RBRF" inst="1" lnType="RBRF_OpEx" />
          <LN prefix="" lnClass="PTRC" inst="1" lnType="PTRC_Tr_Op" />
          <LN prefix="" lnClass="XCBR" inst="1" lnType="XCBR_Pos" />
          <LN prefix="" lnClass="MMXU" inst="1" lnType="MMXU_PhV_A_TotW_TotVAr" />
        </LDevice>
      </Server>
    </AccessPoint>
  </IED>
  <IED name="IED_L45_B5" manufacturer="gridprot (simulation)" type="SimIED" configVersion="1">
    <AccessPoint name="AP1">
      <Server>
        <Authentication />
        <LDevice inst="PROT">
          <LN0 lnClass="LLN0" inst="" lnType="LLN0_Mod_Beh_Health">
            <DataSet name="dsTrip">
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="q" fc="ST" />
            </DataSet>
            <GSEControl name="gcbTrip" datSet="dsTrip" appID="IED_L45_B5" confRev="1" type="GOOSE" />
            <Inputs>
              <ExtRef iedName="IED_L45_B4" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L45_B4" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L57_B5" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L57_B5" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
            </Inputs>
          </LN0>
          <LN prefix="" lnClass="LPHD" inst="1" lnType="LPHD_PhyHealth" />
          <LN prefix="" lnClass="PDIS" inst="1" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PDIS" inst="2" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PSCH" inst="1" lnType="PSCH_ProTx_ProRx_Op" />
          <LN prefix="" lnClass="PTOC" inst="1" lnType="PTOC_Str_Op" />
          <LN prefix="" lnClass="RBRF" inst="1" lnType="RBRF_OpEx" />
          <LN prefix="" lnClass="PTRC" inst="1" lnType="PTRC_Tr_Op" />
          <LN prefix="" lnClass="XCBR" inst="1" lnType="XCBR_Pos" />
          <LN prefix="" lnClass="MMXU" inst="1" lnType="MMXU_PhV_A_TotW_TotVAr" />
        </LDevice>
      </Server>
    </AccessPoint>
  </IED>
  <IED name="IED_L46_B4" manufacturer="gridprot (simulation)" type="SimIED" configVersion="1">
    <AccessPoint name="AP1">
      <Server>
        <Authentication />
        <LDevice inst="PROT">
          <LN0 lnClass="LLN0" inst="" lnType="LLN0_Mod_Beh_Health">
            <DataSet name="dsTrip">
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="q" fc="ST" />
            </DataSet>
            <GSEControl name="gcbTrip" datSet="dsTrip" appID="IED_L46_B4" confRev="1" type="GOOSE" />
            <Inputs>
              <ExtRef iedName="IED_L46_B6" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L46_B6" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L45_B4" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L45_B4" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
            </Inputs>
          </LN0>
          <LN prefix="" lnClass="LPHD" inst="1" lnType="LPHD_PhyHealth" />
          <LN prefix="" lnClass="PDIS" inst="1" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PDIS" inst="2" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PSCH" inst="1" lnType="PSCH_ProTx_ProRx_Op" />
          <LN prefix="" lnClass="PTOC" inst="1" lnType="PTOC_Str_Op" />
          <LN prefix="" lnClass="RBRF" inst="1" lnType="RBRF_OpEx" />
          <LN prefix="" lnClass="PTRC" inst="1" lnType="PTRC_Tr_Op" />
          <LN prefix="" lnClass="XCBR" inst="1" lnType="XCBR_Pos" />
          <LN prefix="" lnClass="MMXU" inst="1" lnType="MMXU_PhV_A_TotW_TotVAr" />
        </LDevice>
      </Server>
    </AccessPoint>
  </IED>
  <IED name="IED_L46_B6" manufacturer="gridprot (simulation)" type="SimIED" configVersion="1">
    <AccessPoint name="AP1">
      <Server>
        <Authentication />
        <LDevice inst="PROT">
          <LN0 lnClass="LLN0" inst="" lnType="LLN0_Mod_Beh_Health">
            <DataSet name="dsTrip">
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="q" fc="ST" />
            </DataSet>
            <GSEControl name="gcbTrip" datSet="dsTrip" appID="IED_L46_B6" confRev="1" type="GOOSE" />
            <Inputs>
              <ExtRef iedName="IED_L46_B4" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L46_B4" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L69_B6" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L69_B6" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
            </Inputs>
          </LN0>
          <LN prefix="" lnClass="LPHD" inst="1" lnType="LPHD_PhyHealth" />
          <LN prefix="" lnClass="PDIS" inst="1" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PDIS" inst="2" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PSCH" inst="1" lnType="PSCH_ProTx_ProRx_Op" />
          <LN prefix="" lnClass="PTOC" inst="1" lnType="PTOC_Str_Op" />
          <LN prefix="" lnClass="RBRF" inst="1" lnType="RBRF_OpEx" />
          <LN prefix="" lnClass="PTRC" inst="1" lnType="PTRC_Tr_Op" />
          <LN prefix="" lnClass="XCBR" inst="1" lnType="XCBR_Pos" />
          <LN prefix="" lnClass="MMXU" inst="1" lnType="MMXU_PhV_A_TotW_TotVAr" />
        </LDevice>
      </Server>
    </AccessPoint>
  </IED>
  <IED name="IED_L57_B5" manufacturer="gridprot (simulation)" type="SimIED" configVersion="1">
    <AccessPoint name="AP1">
      <Server>
        <Authentication />
        <LDevice inst="PROT">
          <LN0 lnClass="LLN0" inst="" lnType="LLN0_Mod_Beh_Health">
            <DataSet name="dsTrip">
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="q" fc="ST" />
            </DataSet>
            <GSEControl name="gcbTrip" datSet="dsTrip" appID="IED_L57_B5" confRev="1" type="GOOSE" />
            <Inputs>
              <ExtRef iedName="IED_L57_B7" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L57_B7" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L45_B5" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L45_B5" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
            </Inputs>
          </LN0>
          <LN prefix="" lnClass="LPHD" inst="1" lnType="LPHD_PhyHealth" />
          <LN prefix="" lnClass="PDIS" inst="1" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PDIS" inst="2" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PSCH" inst="1" lnType="PSCH_ProTx_ProRx_Op" />
          <LN prefix="" lnClass="PTOC" inst="1" lnType="PTOC_Str_Op" />
          <LN prefix="" lnClass="RBRF" inst="1" lnType="RBRF_OpEx" />
          <LN prefix="" lnClass="PTRC" inst="1" lnType="PTRC_Tr_Op" />
          <LN prefix="" lnClass="XCBR" inst="1" lnType="XCBR_Pos" />
          <LN prefix="" lnClass="MMXU" inst="1" lnType="MMXU_PhV_A_TotW_TotVAr" />
        </LDevice>
      </Server>
    </AccessPoint>
  </IED>
  <IED name="IED_L57_B7" manufacturer="gridprot (simulation)" type="SimIED" configVersion="1">
    <AccessPoint name="AP1">
      <Server>
        <Authentication />
        <LDevice inst="PROT">
          <LN0 lnClass="LLN0" inst="" lnType="LLN0_Mod_Beh_Health">
            <DataSet name="dsTrip">
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="q" fc="ST" />
            </DataSet>
            <GSEControl name="gcbTrip" datSet="dsTrip" appID="IED_L57_B7" confRev="1" type="GOOSE" />
            <Inputs>
              <ExtRef iedName="IED_L57_B5" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L57_B5" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L78_B7" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L78_B7" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
            </Inputs>
          </LN0>
          <LN prefix="" lnClass="LPHD" inst="1" lnType="LPHD_PhyHealth" />
          <LN prefix="" lnClass="PDIS" inst="1" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PDIS" inst="2" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PSCH" inst="1" lnType="PSCH_ProTx_ProRx_Op" />
          <LN prefix="" lnClass="PTOC" inst="1" lnType="PTOC_Str_Op" />
          <LN prefix="" lnClass="RBRF" inst="1" lnType="RBRF_OpEx" />
          <LN prefix="" lnClass="PTRC" inst="1" lnType="PTRC_Tr_Op" />
          <LN prefix="" lnClass="XCBR" inst="1" lnType="XCBR_Pos" />
          <LN prefix="" lnClass="MMXU" inst="1" lnType="MMXU_PhV_A_TotW_TotVAr" />
        </LDevice>
      </Server>
    </AccessPoint>
  </IED>
  <IED name="IED_L69_B6" manufacturer="gridprot (simulation)" type="SimIED" configVersion="1">
    <AccessPoint name="AP1">
      <Server>
        <Authentication />
        <LDevice inst="PROT">
          <LN0 lnClass="LLN0" inst="" lnType="LLN0_Mod_Beh_Health">
            <DataSet name="dsTrip">
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="q" fc="ST" />
            </DataSet>
            <GSEControl name="gcbTrip" datSet="dsTrip" appID="IED_L69_B6" confRev="1" type="GOOSE" />
            <Inputs>
              <ExtRef iedName="IED_L69_B9" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L69_B9" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L46_B6" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L46_B6" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
            </Inputs>
          </LN0>
          <LN prefix="" lnClass="LPHD" inst="1" lnType="LPHD_PhyHealth" />
          <LN prefix="" lnClass="PDIS" inst="1" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PDIS" inst="2" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PSCH" inst="1" lnType="PSCH_ProTx_ProRx_Op" />
          <LN prefix="" lnClass="PTOC" inst="1" lnType="PTOC_Str_Op" />
          <LN prefix="" lnClass="RBRF" inst="1" lnType="RBRF_OpEx" />
          <LN prefix="" lnClass="PTRC" inst="1" lnType="PTRC_Tr_Op" />
          <LN prefix="" lnClass="XCBR" inst="1" lnType="XCBR_Pos" />
          <LN prefix="" lnClass="MMXU" inst="1" lnType="MMXU_PhV_A_TotW_TotVAr" />
        </LDevice>
      </Server>
    </AccessPoint>
  </IED>
  <IED name="IED_L69_B9" manufacturer="gridprot (simulation)" type="SimIED" configVersion="1">
    <AccessPoint name="AP1">
      <Server>
        <Authentication />
        <LDevice inst="PROT">
          <LN0 lnClass="LLN0" inst="" lnType="LLN0_Mod_Beh_Health">
            <DataSet name="dsTrip">
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="q" fc="ST" />
            </DataSet>
            <GSEControl name="gcbTrip" datSet="dsTrip" appID="IED_L69_B9" confRev="1" type="GOOSE" />
            <Inputs>
              <ExtRef iedName="IED_L69_B6" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L69_B6" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L89_B9" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L89_B9" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
            </Inputs>
          </LN0>
          <LN prefix="" lnClass="LPHD" inst="1" lnType="LPHD_PhyHealth" />
          <LN prefix="" lnClass="PDIS" inst="1" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PDIS" inst="2" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PSCH" inst="1" lnType="PSCH_ProTx_ProRx_Op" />
          <LN prefix="" lnClass="PTOC" inst="1" lnType="PTOC_Str_Op" />
          <LN prefix="" lnClass="RBRF" inst="1" lnType="RBRF_OpEx" />
          <LN prefix="" lnClass="PTRC" inst="1" lnType="PTRC_Tr_Op" />
          <LN prefix="" lnClass="XCBR" inst="1" lnType="XCBR_Pos" />
          <LN prefix="" lnClass="MMXU" inst="1" lnType="MMXU_PhV_A_TotW_TotVAr" />
        </LDevice>
      </Server>
    </AccessPoint>
  </IED>
  <IED name="IED_L78_B7" manufacturer="gridprot (simulation)" type="SimIED" configVersion="1">
    <AccessPoint name="AP1">
      <Server>
        <Authentication />
        <LDevice inst="PROT">
          <LN0 lnClass="LLN0" inst="" lnType="LLN0_Mod_Beh_Health">
            <DataSet name="dsTrip">
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="q" fc="ST" />
            </DataSet>
            <GSEControl name="gcbTrip" datSet="dsTrip" appID="IED_L78_B7" confRev="1" type="GOOSE" />
            <Inputs>
              <ExtRef iedName="IED_L78_B8" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L78_B8" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L57_B7" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L57_B7" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
            </Inputs>
          </LN0>
          <LN prefix="" lnClass="LPHD" inst="1" lnType="LPHD_PhyHealth" />
          <LN prefix="" lnClass="PDIS" inst="1" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PDIS" inst="2" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PSCH" inst="1" lnType="PSCH_ProTx_ProRx_Op" />
          <LN prefix="" lnClass="PTOC" inst="1" lnType="PTOC_Str_Op" />
          <LN prefix="" lnClass="RBRF" inst="1" lnType="RBRF_OpEx" />
          <LN prefix="" lnClass="PTRC" inst="1" lnType="PTRC_Tr_Op" />
          <LN prefix="" lnClass="XCBR" inst="1" lnType="XCBR_Pos" />
          <LN prefix="" lnClass="MMXU" inst="1" lnType="MMXU_PhV_A_TotW_TotVAr" />
        </LDevice>
      </Server>
    </AccessPoint>
  </IED>
  <IED name="IED_L78_B8" manufacturer="gridprot (simulation)" type="SimIED" configVersion="1">
    <AccessPoint name="AP1">
      <Server>
        <Authentication />
        <LDevice inst="PROT">
          <LN0 lnClass="LLN0" inst="" lnType="LLN0_Mod_Beh_Health">
            <DataSet name="dsTrip">
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="q" fc="ST" />
            </DataSet>
            <GSEControl name="gcbTrip" datSet="dsTrip" appID="IED_L78_B8" confRev="1" type="GOOSE" />
            <Inputs>
              <ExtRef iedName="IED_L78_B7" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L78_B7" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L89_B8" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L89_B8" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
            </Inputs>
          </LN0>
          <LN prefix="" lnClass="LPHD" inst="1" lnType="LPHD_PhyHealth" />
          <LN prefix="" lnClass="PDIS" inst="1" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PDIS" inst="2" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PSCH" inst="1" lnType="PSCH_ProTx_ProRx_Op" />
          <LN prefix="" lnClass="PTOC" inst="1" lnType="PTOC_Str_Op" />
          <LN prefix="" lnClass="RBRF" inst="1" lnType="RBRF_OpEx" />
          <LN prefix="" lnClass="PTRC" inst="1" lnType="PTRC_Tr_Op" />
          <LN prefix="" lnClass="XCBR" inst="1" lnType="XCBR_Pos" />
          <LN prefix="" lnClass="MMXU" inst="1" lnType="MMXU_PhV_A_TotW_TotVAr" />
        </LDevice>
      </Server>
    </AccessPoint>
  </IED>
  <IED name="IED_L89_B8" manufacturer="gridprot (simulation)" type="SimIED" configVersion="1">
    <AccessPoint name="AP1">
      <Server>
        <Authentication />
        <LDevice inst="PROT">
          <LN0 lnClass="LLN0" inst="" lnType="LLN0_Mod_Beh_Health">
            <DataSet name="dsTrip">
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="q" fc="ST" />
            </DataSet>
            <GSEControl name="gcbTrip" datSet="dsTrip" appID="IED_L89_B8" confRev="1" type="GOOSE" />
            <Inputs>
              <ExtRef iedName="IED_L89_B9" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L89_B9" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L78_B8" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L78_B8" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
            </Inputs>
          </LN0>
          <LN prefix="" lnClass="LPHD" inst="1" lnType="LPHD_PhyHealth" />
          <LN prefix="" lnClass="PDIS" inst="1" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PDIS" inst="2" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PSCH" inst="1" lnType="PSCH_ProTx_ProRx_Op" />
          <LN prefix="" lnClass="PTOC" inst="1" lnType="PTOC_Str_Op" />
          <LN prefix="" lnClass="RBRF" inst="1" lnType="RBRF_OpEx" />
          <LN prefix="" lnClass="PTRC" inst="1" lnType="PTRC_Tr_Op" />
          <LN prefix="" lnClass="XCBR" inst="1" lnType="XCBR_Pos" />
          <LN prefix="" lnClass="MMXU" inst="1" lnType="MMXU_PhV_A_TotW_TotVAr" />
        </LDevice>
      </Server>
    </AccessPoint>
  </IED>
  <IED name="IED_L89_B9" manufacturer="gridprot (simulation)" type="SimIED" configVersion="1">
    <AccessPoint name="AP1">
      <Server>
        <Authentication />
        <LDevice inst="PROT">
          <LN0 lnClass="LLN0" inst="" lnType="LLN0_Mod_Beh_Health">
            <DataSet name="dsTrip">
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PTRC" lnInst="1" doName="Tr" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="q" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" fc="ST" />
              <FCDA ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="q" fc="ST" />
            </DataSet>
            <GSEControl name="gcbTrip" datSet="dsTrip" appID="IED_L89_B9" confRev="1" type="GOOSE" />
            <Inputs>
              <ExtRef iedName="IED_L89_B8" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L89_B8" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L69_B9" ldInst="PROT" prefix="" lnClass="PSCH" lnInst="1" doName="ProTx" daName="stVal" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
              <ExtRef iedName="IED_L69_B9" ldInst="PROT" prefix="" lnClass="RBRF" lnInst="1" doName="OpEx" daName="general" serviceType="GOOSE" srcCBName="gcbTrip" srcLDInst="PROT" />
            </Inputs>
          </LN0>
          <LN prefix="" lnClass="LPHD" inst="1" lnType="LPHD_PhyHealth" />
          <LN prefix="" lnClass="PDIS" inst="1" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PDIS" inst="2" lnType="PDIS_Str_Op" />
          <LN prefix="" lnClass="PSCH" inst="1" lnType="PSCH_ProTx_ProRx_Op" />
          <LN prefix="" lnClass="PTOC" inst="1" lnType="PTOC_Str_Op" />
          <LN prefix="" lnClass="RBRF" inst="1" lnType="RBRF_OpEx" />
          <LN prefix="" lnClass="PTRC" inst="1" lnType="PTRC_Tr_Op" />
          <LN prefix="" lnClass="XCBR" inst="1" lnType="XCBR_Pos" />
          <LN prefix="" lnClass="MMXU" inst="1" lnType="MMXU_PhV_A_TotW_TotVAr" />
        </LDevice>
      </Server>
    </AccessPoint>
  </IED>
  <IED name="IED_UV_B5" manufacturer="gridprot (simulation)" type="SimIED" configVersion="1">
    <AccessPoint name="AP1">
      <Server>
        <Authentication />
        <LDevice inst="PROT">
          <LN0 lnClass="LLN0" inst="" lnType="LLN0_Mod_Beh_Health" />
          <LN prefix="" lnClass="LPHD" inst="1" lnType="LPHD_PhyHealth" />
          <LN prefix="" lnClass="PTUV" inst="1" lnType="PTUV_Str_Op" />
          <LN prefix="" lnClass="MMXU" inst="1" lnType="MMXU_PhV" />
        </LDevice>
      </Server>
    </AccessPoint>
  </IED>
  <IED name="STATCOM_B5" manufacturer="gridprot (simulation)" type="SimIED" configVersion="1">
    <AccessPoint name="AP1">
      <Server>
        <Authentication />
        <LDevice inst="CTRL">
          <LN0 lnClass="LLN0" inst="" lnType="LLN0_Mod_Beh_Health" />
          <LN prefix="" lnClass="LPHD" inst="1" lnType="LPHD_PhyHealth" />
          <LN prefix="" lnClass="MMXU" inst="1" lnType="MMXU_PhV_TotVAr" />
          <LN prefix="" lnClass="GGIO" inst="1" lnType="GGIO_AnIn1_Ind1" />
        </LDevice>
      </Server>
    </AccessPoint>
  </IED>
  <DataTypeTemplates>
    <LNodeType id="GGIO_AnIn1_Ind1" lnClass="GGIO">
      <DO name="AnIn1" type="MV" />
      <DO name="Ind1" type="SPS" />
    </LNodeType>
    <LNodeType id="LLN0_Mod_Beh_Health" lnClass="LLN0">
      <DO name="Mod" type="ENS" />
      <DO name="Beh" type="ENS" />
      <DO name="Health" type="ENS" />
    </LNodeType>
    <LNodeType id="LPHD_PhyHealth" lnClass="LPHD">
      <DO name="PhyHealth" type="ENS" />
    </LNodeType>
    <LNodeType id="MMXU_PhV" lnClass="MMXU">
      <DO name="PhV" type="WYE" />
    </LNodeType>
    <LNodeType id="MMXU_PhV_A_TotW_TotVAr" lnClass="MMXU">
      <DO name="PhV" type="WYE" />
      <DO name="A" type="WYE" />
      <DO name="TotW" type="MV" />
      <DO name="TotVAr" type="MV" />
    </LNodeType>
    <LNodeType id="MMXU_PhV_TotVAr" lnClass="MMXU">
      <DO name="PhV" type="WYE" />
      <DO name="TotVAr" type="MV" />
    </LNodeType>
    <LNodeType id="PDIS_Str_Op" lnClass="PDIS">
      <DO name="Str" type="ACD" />
      <DO name="Op" type="ACT" />
    </LNodeType>
    <LNodeType id="PSCH_ProTx_ProRx_Op" lnClass="PSCH">
      <DO name="ProTx" type="SPS" />
      <DO name="ProRx" type="SPS" />
      <DO name="Op" type="ACT" />
    </LNodeType>
    <LNodeType id="PTOC_Str_Op" lnClass="PTOC">
      <DO name="Str" type="ACD" />
      <DO name="Op" type="ACT" />
    </LNodeType>
    <LNodeType id="PTRC_Tr_Op" lnClass="PTRC">
      <DO name="Tr" type="ACT" />
      <DO name="Op" type="ACT" />
    </LNodeType>
    <LNodeType id="PTUV_Str_Op" lnClass="PTUV">
      <DO name="Str" type="ACD" />
      <DO name="Op" type="ACT" />
    </LNodeType>
    <LNodeType id="RBRF_OpEx" lnClass="RBRF">
      <DO name="OpEx" type="ACT" />
    </LNodeType>
    <LNodeType id="XCBR_Pos" lnClass="XCBR">
      <DO name="Pos" type="DPS" />
    </LNodeType>
    <DOType id="ACD" cdc="ACD">
      <DA name="general" fc="ST" bType="BOOLEAN" />
      <DA name="dirGeneral" fc="ST" bType="Enum" type="FaultDirectionKind" />
      <DA name="q" fc="ST" bType="Quality" />
      <DA name="t" fc="ST" bType="Timestamp" />
    </DOType>
    <DOType id="ACT" cdc="ACT">
      <DA name="general" fc="ST" bType="BOOLEAN" />
      <DA name="q" fc="ST" bType="Quality" />
      <DA name="t" fc="ST" bType="Timestamp" />
    </DOType>
    <DOType id="CMV" cdc="CMV">
      <DA name="cVal" fc="MX" bType="Struct" type="Vector" />
      <DA name="q" fc="MX" bType="Quality" />
      <DA name="t" fc="MX" bType="Timestamp" />
    </DOType>
    <DOType id="DPS" cdc="DPS">
      <DA name="stVal" fc="ST" bType="Dbpos" />
      <DA name="q" fc="ST" bType="Quality" />
      <DA name="t" fc="ST" bType="Timestamp" />
    </DOType>
    <DOType id="ENS" cdc="ENS">
      <DA name="stVal" fc="ST" bType="Enum" type="BehaviourModeKind" />
      <DA name="q" fc="ST" bType="Quality" />
      <DA name="t" fc="ST" bType="Timestamp" />
    </DOType>
    <DOType id="MV" cdc="MV">
      <DA name="mag" fc="MX" bType="Struct" type="AnalogueValue" />
      <DA name="q" fc="MX" bType="Quality" />
      <DA name="t" fc="MX" bType="Timestamp" />
    </DOType>
    <DOType id="SPS" cdc="SPS">
      <DA name="stVal" fc="ST" bType="BOOLEAN" />
      <DA name="q" fc="ST" bType="Quality" />
      <DA name="t" fc="ST" bType="Timestamp" />
    </DOType>
    <DOType id="WYE" cdc="WYE">
      <SDO name="phsA" type="CMV" />
      <SDO name="phsB" type="CMV" />
      <SDO name="phsC" type="CMV" />
    </DOType>
    <DAType id="AnalogueValue">
      <BDA name="f" bType="FLOAT32" />
    </DAType>
    <DAType id="Vector">
      <BDA name="mag" bType="Struct" type="AnalogueValue" />
    </DAType>
    <EnumType id="BehaviourModeKind">
      <EnumVal ord="1">on</EnumVal>
      <EnumVal ord="2">on-blocked</EnumVal>
      <EnumVal ord="3">test</EnumVal>
      <EnumVal ord="4">test/blocked</EnumVal>
      <EnumVal ord="5">off</EnumVal>
    </EnumType>
    <EnumType id="FaultDirectionKind">
      <EnumVal ord="1">unknown</EnumVal>
      <EnumVal ord="2">forward</EnumVal>
      <EnumVal ord="3">backward</EnumVal>
      <EnumVal ord="4">both</EnumVal>
    </EnumType>
  </DataTypeTemplates>
</SCL>