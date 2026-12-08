# Timber 批改確認後的同步缺口：原差異與 T4 修正

T4 修正不改產品、不更改原期待、不延長 timeout、不忽略 22 項原 exact 差異。T3與L的原artifact、原比較紅及153項基底保留證據都繼續保存。新增等待只將最後的`timber-batch-confirmed`採樣移到原表單資格與catalog讀取完成之後。

## 原始觀察

- 唯一非UUID差異run：`face-existingTimber-1400`。
- 唯一state：`face / timber-batch-confirmed / 1400 / 900 / main / body`。
- 呼叫：`renderFaceInspector`，expectedCoverage=`face-inspector`。
- T3與L的inventory.bodyText **逐字相同**，均顯示`正在核對原生資格…`；六個timberEdit DOM節點的完整描述也相同。preview按鈕visible=true、enabled=false。
- 兩版characterization.before的face pane都是0 fields、0 details。T3 after仍0/0；L after為20 fields、1 details，另新增一個top=left=0的scroll容器。
- 原exact總606葉：584項另有完整UUID雙射證明，22項就是這個state的結構差異。沒有把後者稱為UUID或當作噪音。

兩版inventory完整bodyText與六控制實際值在`settlement-evidence.json`；全部22項原物件在`residual-22.json`，before缺key有明示，不以null混同不存在。

## 非同步來源鏈

| 同一來源區塊 | T3行號 | L行號 | 具體行為 |
| --- | ---: | ---: | --- |
| timber-edit.js `settled` | 469 | 470 | 清form後await feAfterChange，完成本次批改的呈現更新。 |
| app.js `feAfterChange` | 6387 | 6421 | 載入目前面資料，最後呼renderFaceInspector。 |
| timber-edit.js `renderInspector` | 361 | 362 | 多選角材且沒有form時建立新batch，呼loadBatch(value)而不await。 |
| timber-edit.js `loadBatch` | 322 | 323 | await eligibility read及catalog/read檢查，finally renderBatch/bind/updateActions才建立完整欄位並啟用preview。 |

上述四個來源區塊在T3與L **逐字相同**，各自commit、行號、原文與區塊SHA已保存。整個timber-edit.js在P另有作用域選擇器改動，因此此處僅聲稱這四段控制流程相同，沒有誇稱整檔相同。

原face測具第43行在確認後只等`fe.timbers.length===2 && fe.timbers.every(t=>t.B===40)`。這證明正式尺寸已套用，不能證明自動重開的batch完成後續唯讀資格/catalog查詢。兩版同為loading的inventory直接證明採樣開始時前一個動作仍有這段呈現餘波；L的兩個rAF內剛好完成，T3尚未完成。這個解釋仍要由相同T4完成訊號的兩產品重驗閉環，不能直接把舊差異改判通過。

## 22項具名原差異

以下每項before皆為key不存在。完整after物件含type、selection、selected label等欄保留在JSON；此表只作閱讀索引。

| # | 原JSON path | after欄位／狀態 |
| --- | --- | --- |
| 1 | `$.after.panes[0].nestedScroll[3]` | `section:nth-child(4)>main:nth-child(2)>div:nth-child(1)>aside:nth-child(4)`；left=0、top=0 |
| 2 | `$.after.panes[4].fields[0]` | `section:nth-child(1)>div:nth-child(2)>fieldset:nth-child(1)>legend:nth-child(1)>label:nth-child(1)>input:nth-child(1)`；value="on"、checked=false、disabled=false |
| 3 | `$.after.panes[4].fields[1]` | `#timberEditAMode`；value=""、checked=null、disabled=true |
| 4 | `$.after.panes[4].fields[2]` | `#timberEditAValue`；value=""、checked=false、disabled=true |
| 5 | `$.after.panes[4].fields[3]` | `#timberEditASource`；value=""、checked=null、disabled=true |
| 6 | `$.after.panes[4].fields[4]` | `#timberEditAOverrideMode`；value="none"、checked=null、disabled=true |
| 7 | `$.after.panes[4].fields[5]` | `#timberEditAOverrideSource`；value=""、checked=null、disabled=true |
| 8 | `$.after.panes[4].fields[6]` | `#timberEditAOverrideValue`；value=""、checked=false、disabled=true |
| 9 | `$.after.panes[4].fields[7]` | `section:nth-child(1)>div:nth-child(2)>fieldset:nth-child(2)>legend:nth-child(1)>label:nth-child(1)>input:nth-child(1)`；value="on"、checked=false、disabled=false |
| 10 | `$.after.panes[4].fields[8]` | `#timberEditBMode`；value=""、checked=null、disabled=true |
| 11 | `$.after.panes[4].fields[9]` | `#timberEditBValue`；value=""、checked=false、disabled=true |
| 12 | `$.after.panes[4].fields[10]` | `#timberEditBSource`；value=""、checked=null、disabled=true |
| 13 | `$.after.panes[4].fields[11]` | `#timberEditBOverrideMode`；value="none"、checked=null、disabled=true |
| 14 | `$.after.panes[4].fields[12]` | `#timberEditBOverrideSource`；value=""、checked=null、disabled=true |
| 15 | `$.after.panes[4].fields[13]` | `#timberEditBOverrideValue`；value=""、checked=false、disabled=true |
| 16 | `$.after.panes[4].fields[14]` | `section:nth-child(1)>div:nth-child(2)>fieldset:nth-child(3)>legend:nth-child(1)>label:nth-child(1)>input:nth-child(1)`；value="on"、checked=false、disabled=false |
| 17 | `$.after.panes[4].fields[15]` | `#timberEditRole`；value=""、checked=null、disabled=true |
| 18 | `$.after.panes[4].fields[16]` | `section:nth-child(1)>div:nth-child(2)>fieldset:nth-child(4)>legend:nth-child(1)>label:nth-child(1)>input:nth-child(1)`；value="on"、checked=false、disabled=false |
| 19 | `$.after.panes[4].fields[17]` | `#timberEditPriority`；value=""、checked=false、disabled=true |
| 20 | `$.after.panes[4].fields[18]` | `section:nth-child(1)>div:nth-child(2)>fieldset:nth-child(5)>legend:nth-child(1)>label:nth-child(1)>input:nth-child(1)`；value="on"、checked=false、disabled=false |
| 21 | `$.after.panes[4].fields[19]` | `#timberEditDirection`；value=""、checked=null、disabled=true |
| 22 | `$.after.panes[4].details[0]` | `section:nth-child(1)>details:nth-child(3)`；open=false |

## 最小修正與完成判準

保留原native B===40等待，接著只讀等待以下三者同時成立，再執行原scan：

1. 原`#faceInspectorContent #timberEditForm[data-mode="batch"]`存在。
2. 該form中原`[data-timber-patch="B"]`存在，證明已建立完整batch欄位。
3. 該form中的原`#timberEditPreview`存在、disabled=false且hidden=false，證明資格讀取不是loading或舊preview待確認表單。

沒有寫value/checked/focus/scroll，沒有呼private loadBatch或renderer，也沒有增加新semantic assertion。若資格讀取失敗或控制不出現，沿原20秒wait timeout失敗，不放寬為接受空pane。

新driver SHA-256：`ba3bda720e0dcdf8be329a793c3989ddaf72320ffd0c9d8d16d0165999752d3f`；patch SHA-256：`d6fbe3de9ab410ed88f545f67c029ae36bd8c02032a14fc3975aeaeea6e037a9`。採入前的 `node --check` 與 `git apply --check` 均通過。其後完整 T4 before 已由 [48059627503](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48059627503) 收齊 54 組／820 traces，兩寬 confirmed 狀態在重畫兩端都有 20 欄與 1 個 details；正式 after 仍須使用同版測具逐項比對。

## 153項基底行為與條文

原T3 55 states共153個純呈現葉差異，在L逐path、before/after原值、renderer與分類完全保留：153相同、0改變、0遺漏。L的175正好是原153加這22項。`baseline-153-preservation.json`記錄完整proof路徑與SHA。

這20個新增控制是D7角材批改表單，不是D53房間候選原字串，不能用D53:1057直接豁免其出現時間差。I65:1977–1978也不授權這個呈現結構差異；兩版no-write gate均綠，沒有project/history/attachment新增寫入，未牽涉替draftRevision定案。這裡需要解決的是測具明確觀察同一已完成畫面，而非放寬同功能要求。

## 重驗範圍

| 方案 | 能證明 | 限制／用途 |
| --- | --- | --- |
| 兩產品各existingTimber兩寬，共4 runs | 驗證這個末步同步訊號及22項差異是否消失。 | 僅診斷；不能替代原完整producer freeze，不能混52舊+2新作正式54。 |
| 兩產品各完整54，共108 runs | 新T4完整before freeze及同producer的完整after；所有820 state與各pane特徵都重新對照。 | 本輪正式驗收所需，符合原verifier的producer_sha256模型。 |

修改雖只在existingTimber流程，face driver整檔SHA會變動，其他face family的來源身分也隨之改變。原verifier凍結producer集合，因此應使用parent T3、唯一face wait改動的T4測試commit收完整54 before，再以產品P與同T4 producer收完整54 after。其他畫面不改等待、不改原期待、比較器不改；舊T3/L結果及22紅不能覆寫。


## 原件位置

本附錄的 JSON 保留當時觀察原值與來源座標；其中暫存路徑是歷史分析位置，不是永久下載連結。完整來源可由 [T3 原 CI](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48047065913) 與 [L 原 CI](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48052638718) 的原 artifact 重建。可重現命令見 [差異診斷說明](../inspector_identity_review.md)，新 T4 來源與 hash 見 [主報告](../inspector-scoped-restore.md)。
