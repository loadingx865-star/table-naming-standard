# 源码别名归一映射（v1.6）

> 版本以仓库根目录 `VERSION` 为准，变更记录见 `CHANGELOG.md`。
> 来源：`源代码` 目录 49 个 SQL 文件，`scripts/check_sql.py --dump-aliases` 导出，共 266 个别名。
> 目标态：每个别名对应唯一标准中文名（`field-dictionary.md`）与唯一英文物理名（`physical-naming.md`）。

## 一、总体情况

| 处理方式 | 数量 | 含义 |
|---|---|---|
| ✅ 直接改名（M） | 55 | 字典已有标准名，改别名即可 |
| ➕ 新增字段（N） | 133 | 字典无此概念，需走 `SKILL.md` 第 6 节登记 |
| 🔧 需改造（T） | 68 | 不是改名能解决：口径错、名实不符、拼写错、风格不统一 |
| 🗑 废弃/占位（X） | 10 | `NULL` 或空串占位列，删除或补录 |
| **合计** | **266** | |

> **最值得注意的一组数字**：266 个别名里有 133 个概念字典从未定义过。原因是字典只勘察了采购侧 12 张 Excel 表，而源码覆盖到 OMS 销售侧（客户、设计师、国补、审图、拆单、出库），这部分是规范的真实空白，不能靠改名解决。

## 二、归并五步法

1. **能对上字典的直接改**：别名 → 字典标准名 → 物理名（见第五节 M 类）。
2. **字典没有但概念清晰的**：先给出候选名与类型，走新增字段流程，确认后补入字典（N 类，本表已给候选名，仍需用户确认口径）。
3. **用数字/字母后缀表达口径的**：口径必须进名字。`amt1`/`amt2` → `original_order_amt`/`amend_order_amt`；`fullStorageTime1` 这类直接并回主名。
4. **名实不符的先核内容再改名**：`fullDeliveryCycle1` 实际存的是发货日期，`orderDate` 实际是“接单至入库的天数”——名字改了但内容没核对，等于把错误固化。
5. **占位列删除或补录**：8 个 `NULL AS xxx` 列（`cabinetExpired`、`delayDays` 等）加 2 个空串列（`deliveryCycle`、`sectorDep`），既没数据也没口径，留在表里只会让人误以为有值。

## 三、多源别名裁定

266 个别名中有 45 个在不同文件里指向多个表达式，要分三种情况处理：

- **4 个真正的语义冲突**：不同源列被叫成同一个名字，必须拆开。
- **25 个兜底表达式**：`IFNULL`/`COALESCE`/`CASE` 取了第二个列做兜底。不算冲突，但必须定清优先级，否则同一别名在不同文件里取到的可能是不同列。
- **16 个口径差异**：列名相同，差异只在 `SUM(CASE WHEN ...)` 的过滤条件。别名可保留，但口径必须写明，否则读数的人无法判断可比性。

### 3.1 语义冲突（必须拆名，共 4 个）

| 别名 | 表达式数 | 涉及的列 | 裁定 |
|---|---|---|---|
| `orderStatus` | 2 | order_status | 新增 `订单状态 order_status`，与 `采购订单状态` 分开 |
| `orderType` | 3 | order_type | 统一 `order_type`，并注明来自 SRM 还是 OMS |
| `planDeliveryDate` | 3 | plan_delivery_date、purchase_lead_time | `plan_delivery_date` 归 `计划交货日期`；`purchase_lead_time` 另立 `采购交期` |
| `productCategory` | 3 | belonging_category、product_category | 按值拆 `商品分类 category_l1` 与 `品类 category_l2`，不得 COALESCE 混用 |

### 3.2 兜底表达式（定优先级，共 25 个）

这类别名形式上是“取 A，A 为空则取 B”。风险是不同文件里 A/B 的顺序可能相反，导致同一指标在两份报表里口径不一致。

| 别名 | 表达式数 | 涉及的列 | 要求 |
|---|---|---|---|
| `allOrderCount` | 2 |  | 统一为 `all_order_cnt`，并在注释写明兜底顺序与业务理由 |
| `allSubmitOrderAmount` | 2 |  | 统一为 `all_submitted_amt`，并在注释写明兜底顺序与业务理由 |
| `allSubmitOrderAreaCount` | 3 |  | 统一为 `all_submitted_area_sqm`，并在注释写明兜底顺序与业务理由 |
| `allSubmitOrderCount` | 2 |  | 统一为 `all_submitted_po_cnt`，并在注释写明兜底顺序与业务理由 |
| `allSubmitOrderInAreaCount` | 2 |  | 统一为 `all_submitted_in_area_po_cnt`，并在注释写明兜底顺序与业务理由 |
| `amt1` | 2 |  | 统一为 `original_order_amt`，并在注释写明兜底顺序与业务理由 |
| `amt2` | 2 |  | 统一为 `amend_order_amt`，并在注释写明兜底顺序与业务理由 |
| `baseInfoName` | 2 | base_info_name、production_base | 统一为 `base_name`，并在注释写明兜底顺序与业务理由 |
| `cabinetArea` | 2 | material_classification、order_total_area、singledoor_area | 统一为 `cabinet_area_sqm`，并在注释写明兜底顺序与业务理由 |
| `customerAddress` | 2 | customer_address、store_address | 统一为 `delivery_address`，并在注释写明兜底顺序与业务理由 |
| `fullDeliveryTime` | 3 | full_delivery_time | 统一为 `full_delivery_date`，并在注释写明兜底顺序与业务理由 |
| `fullStorageTime` | 3 | full_storage_time | 统一为 `inbound_date`，并在注释写明兜底顺序与业务理由 |
| `inOutAreaTotal` | 2 |  | 统一为 `in_out_total_area_sqm`，并在注释写明兜底顺序与业务理由 |
| `offerDate` | 2 | complex_date、offer_date | 统一为 `quote_date`，并在注释写明兜底顺序与业务理由 |
| `offerUserId` | 2 | complex_user_id、offer_user_id | 统一为 `quote_by_id`，并在注释写明兜底顺序与业务理由 |
| `officialContractNumber` | 2 | official_contract_number、temporary_contract_number | 统一为 `sales_contract_no`，并在注释写明兜底顺序与业务理由 |
| `orderOrderInSubmitAreaCount` | 2 |  | 统一为 `amend_submitted_in_area_po_cnt`，并在注释写明兜底顺序与业务理由 |
| `orderOrderOutSubmitAreaCount` | 2 |  | 统一为 `amend_submitted_out_area_po_cnt`，并在注释写明兜底顺序与业务理由 |
| `orderOrderSubmitAreaCount` | 2 |  | 统一为 `amend_submitted_area_sqm`，并在注释写明兜底顺序与业务理由 |
| `originalOrderOutSubmitAreaCount` | 2 |  | 统一为 `original_submitted_out_area_po_cnt`，并在注释写明兜底顺序与业务理由 |
| `originalOrderSubmitAreaCount` | 2 |  | 统一为 `original_submitted_area_sqm`，并在注释写明兜底顺序与业务理由 |
| `province` | 3 |  | 统一为 `province_name`，并在注释写明兜底顺序与业务理由 |
| `purchaseQty` | 2 | purchase_qty | 统一为 `purchase_qty`，并在注释写明兜底顺序与业务理由 |
| `singleDoorArea` | 2 | material_classification、prod_long、prod_wide、singledoor_area | 统一为 `single_door_area_sqm`，并在注释写明兜底顺序与业务理由 |
| `supplierName` | 2 | base_name、order_purchase_flag、supplier_name | 统一为 `supplier_name`，并在注释写明兜底顺序与业务理由 |

### 3.3 口径差异（改注释而非改名，共 16 个）

| 别名 | 表达式数 | 建议 |
|---|---|---|
| `actualAmountAll24` | 3 | 统一为 `current_period_actual_total_amt`，文件头写明各 CASE 的过滤口径 |
| `approvalTime` | 2 | 统一为 `approve_at`，文件头写明各 CASE 的过滤口径 |
| `contractCount` | 2 | 统一为 `overtime_rate`，文件头写明各 CASE 的过滤口径 |
| `contractNumAll24` | 3 | 统一为 `current_period_contract_total_cnt`，文件头写明各 CASE 的过滤口径 |
| `distributorName` | 4 | 统一为 `distributor_name`，文件头写明各 CASE 的过滤口径 |
| `drawingType` | 2 | 统一为 `drawing_type`，文件头写明各 CASE 的过滤口径 |
| `extRemark` | 2 | 统一为 `remark`，文件头写明各 CASE 的过滤口径 |
| `orderNumAll24` | 3 | 统一为 `current_period_order_total_cnt`，文件头写明各 CASE 的过滤口径 |
| `planOrderReceiveDate` | 2 | 统一为 `plan_approve_date`，文件头写明各 CASE 的过滤口径 |
| `planStorageDate` | 4 | 统一为 `plan_inbound_date`，文件头写明各 CASE 的过滤口径 |
| `provinceName` | 3 | 统一为 `province_name`，文件头写明各 CASE 的过滤口径 |
| `remark` | 2 | 统一为 `remark`，文件头写明各 CASE 的过滤口径 |
| `salesCompany` | 3 | 统一为 `sales_company`，文件头写明各 CASE 的过滤口径 |
| `storeName` | 4 | 统一为 `store_name`，文件头写明各 CASE 的过滤口径 |
| `submitDate` | 3 | 统一为 `submit_date`，文件头写明各 CASE 的过滤口径 |
| `totalAreaAll24` | 3 | 统一为 `current_period_area_total_sqm`，文件头写明各 CASE 的过滤口径 |

## 四、需改造而非改名

| 类别 | 别名 | 问题 | 改法 |
|---|---|---|---|
| `ABS` 抹掉时间方向 | `fullDeliveryCycle`、`orderDate`、`defaultCycle`、`deliveryProduct`、`fullDeliveryDelayTime`、`differDay`、`orderDate`（7 处） | 正=逾期/负=提前 的语义丢失，且不可逆 | 去掉 `ABS`，别名改 `_delay_days` / `_remain_days` |
| 百分比拼字符串 | `contractCount`、`orderProportion`、`suborderOrderProportion`、`areaProportion`、`amountProportion`（5 处） | `CONCAT(ROUND(x*100,2),'%')`，文本无法聚合 | 存小数 `ROUND(x/NULLIF(y,0),4)`，格式交给前端 |
| 数字后缀表达口径 | `amt1`/`amt2`、`fullStorageTime1`、`fullDeliveryTime1`、`fullDeliveryCycle1`、`fullStorageCycle1`、`psnName1`、`contractNum23/24/Ls24/All24` 等 30+ 个 | 后缀不表达口径，且 `1` 号列常常名实不符 | 口径进名字，重复列合并 |
| 拼写错误 | `spitBase`、`spitBaseId` | `split` 误写 `spit` | 改 `split_order_base_name` / `_id` |
| 名实不符 | `fullDeliveryCycle1`（实为日期）、`fullStorageCycle1`（实为日期）、`orderDate`（实为天数）、`contractCount`（实为加班率）、`fullDeliveryCycle`（实为间隔） | 看名字完全猜不到内容 | 先核内容，再按内容改名 |
| 单引号别名 | 加班表 5 处 | 非标准标识符，跨库/BI 不兼容 | 去引号 |
| 下划线裸列 | `drawing_date`、`split_order_date`、`plan_approve_date`、`finance_date`、`dis_confirm_date`、`sales_contract_id`、`order_total_area` 等 | 未加别名直接输出，风格与驼峰混杂 | 补标准别名 |
| `*` 通配 | `result.*`（在手数据） | 输出列随子查询变化 | 展开为显式列 |
| 占位空列 | `cabinetExpired`、`delayDays`、`doorPanelOverdue`、`hardware`、`inStorage`、`materialShortage`、`others`、`solidWood`、`deliveryCycle`、`sectorDep` | `NULL` 或 `''`，无口径 | 删除或补录 |

## 五、全量映射表

> 状态：M=直接改名，N=新增字段（候选名待确认），T=需改造，X=废弃/占位。
> 「说明」列只写非显然项；空白表示按标准名直改即可。

| 源码别名 | 标准中文名 | 英文物理名 | 状态 | 说明 |
|---|---|---|---|---|
| `actualAmount23` | `上期实际金额(元)` | `prior_period_actual_amt` | T | 数字后缀表达期间，口径须进名 |
| `actualAmount24` | `本期实际金额(元)` | `current_period_actual_amt` | T | 同上 |
| `actualAmountAll24` | `本期实际金额合计(元)` | `current_period_actual_total_amt` | T | 同上 |
| `actualAmountLs24` | `本期补录金额(元)` | `current_period_supplement_amt` | T | 补录口径须显式命名 |
| `actualDeliveryDate` | `实际交付日期` | `actual_delivery_date` | T | 源为全部入库时间，与入库日期同源；须确认是交付还是入库 |
| `addSubtractAmount` | `增减金额(元)` | `adjust_amt` | N |  |
| `addSubtractName` | `增减项名称` | `adjust_name` | N |  |
| `afterSaleOrderFlag` | `是否售后` | `is_after_sale` | N | 存 Y/N，须转 是/否 |
| `allOrderCount` | `全部订单数` | `all_order_cnt` | N |  |
| `allSubmitOrderAmount` | `全部已提交金额(元)` | `all_submitted_amt` | N |  |
| `allSubmitOrderAreaCount` | `全部已提交平方数` | `all_submitted_area_sqm` | N |  |
| `allSubmitOrderCount` | `全部已提交单数(笔)` | `all_submitted_po_cnt` | N |  |
| `allSubmitOrderInAreaCount` | `全部已提交含面积单数(笔)` | `all_submitted_in_area_po_cnt` | N |  |
| `allSubmitOrderOutAreaCount` | `全部已提交不含面积单数(笔)` | `all_submitted_out_area_po_cnt` | N |  |
| `allSubmitSonOrderCount` | `全部已提交子订单数` | `all_submitted_sub_order_cnt` | N |  |
| `amountProportion` | `金额占比(%)` | `amt_ratio` | T | CONCAT 拼 %，须改数值 |
| `amt1` | `正单金额(元)` | `original_order_amt` | T | 数字后缀，口径须进名 |
| `amt2` | `改补单金额(元)` | `amend_order_amt` | T | 同上 |
| `approvalTime` | `审批时间` | `approve_at` | M | 与 orderPurDate 同源，归并 |
| `area` | `区域` | `region_name` | M |  |
| `areaProportion` | `平方数占比(%)` | `area_ratio` | T | CONCAT 拼 % |
| `availableType` | `可用类型` | `available_type` | N |  |
| `baseConfirmById` | `基地确认人` | `base_confirm_by` | N |  |
| `baseInfoId` | `生产基地ID` | `base_id` | N | 技术字段，报表不输出 |
| `baseInfoName` | `生产基地` | `base_name` | M | 与 base_info_name 归并 |
| `baseName` | `生产基地` | `base_name` | M |  |
| `base_info_name` | `生产基地` | `base_name` | T | 下划线裸列，须统一风格 |
| `cabinetArea` | `柜体面积(㎡)` | `cabinet_area_sqm` | N |  |
| `cabinetExpired` | `柜体逾期` | — | X | NULL 占位列，删除或补录 |
| `cadContractCount` | `CAD合同数` | `cad_contract_cnt` | N |  |
| `cadOrderCount` | `CAD订单数` | `cad_order_cnt` | N |  |
| `changeType` | `改补类型` | `amend_type` | M |  |
| `channelCode` | `下单渠道` | `order_channel` | M | 与 salesChannel 归并 |
| `complexDate` | `报价日期` | `quote_date` | N | 字典无，走新增 |
| `complexToDisConfirmDate` | `报价至审核确认时长(秒)` | `quote_to_confirm_seconds` | T | 秒为单位，建议换算小时 |
| `complexUserId` | `报价人ID` | `quote_by_id` | N | 报表应输出姓名 |
| `confirmProduceCycle` | `确认生产周期(天)` | `confirm_produce_days` | N |  |
| `contractCount` | `加班超时率(%)` | `overtime_rate` | T | 名实不符：率被命名为“合同数”，且 CONCAT 拼 % |
| `contractNum23` | `上期合同数` | `prior_period_contract_cnt` | T | 数字后缀表达期间 |
| `contractNum24` | `本期合同数` | `current_period_contract_cnt` | T |  |
| `contractNumAll24` | `本期合同数合计` | `current_period_contract_total_cnt` | T |  |
| `contractNumLs24` | `本期补录合同数` | `current_period_supplement_contract_cnt` | T |  |
| `contractNumber` | `销售合同号` | `sales_contract_no` | M | 有临时合同号兜底，须注明 |
| `contractStatus` | `合同状态` | `contract_status` | N |  |
| `contractsRemark` | `合同备注` | `contract_remark` | N | 与 remark 争用，每表只留一个 |
| `creationDate` | `创建时间` | `created_at` | M |  |
| `creationToSubmitDate` | `创建至提交时长(秒)` | `create_to_submit_seconds` | T | 建议换算小时 |
| `currentDate` | `取数时间` | `extract_at` | N | NOW() 输出，报表基准时点 |
| `customerAddress` | `收货地址` | `delivery_address` | M | 与 storeAddress 兜底 |
| `customerName` | `客户名称` | `customer_name` | N |  |
| `customerPhone` | `客户电话` | `customer_phone` | N | 须文本类型 |
| `customerType` | `客户类型` | `customer_type` | N |  |
| `daysDiff` | `延期天数` | `delay_days` | M | 与 towingBill 同源，归并 |
| `deepenDesignAmount` | `深化设计金额(元)` | `deepen_design_amt` | N |  |
| `defaultCycle` | `计划生产周期(天)` | `plan_produce_days` | T | ABS 抹方向 |
| `delayDays` | `延期天数` | `delay_days` | X | NULL 占位列 |
| `deliveryCycle` | — | — | X | 空字符串占位列 |
| `deliveryProduct` | `计划生产至采购交期(天)` | `plan_produce_to_pur_days` | T | ABS 抹方向 |
| `departmentName` | `责任部门` | `dept_name` | M |  |
| `designFee` | `设计费(元)` | `design_amt` | N |  |
| `designInvoicingAmount` | `设计开票金额(元)` | `design_invoice_amt` | N |  |
| `designerPhone` | `设计师电话` | `designer_phone` | N | 须文本类型 |
| `designerUserName` | `设计师姓名` | `designer_name` | N |  |
| `differDay` | `计划交期剩余天数` | `plan_remain_days` | T | ABS 抹方向，正负语义丢失 |
| `disComplexUserDate` | `审核确认日期` | `dis_confirm_date` | N | 与 dis_confirm_date 归并 |
| `disConfirmToFinanceDate` | `审核确认至财务时长(秒)` | `confirm_to_finance_seconds` | T | 建议换算小时 |
| `disConfirmUserText` | `审核确认人` | `dis_confirm_by` | N |  |
| `disOfferUserDate` | `报价审核日期` | `quote_review_date` | T | 同源被命名成“报价”日期，语义漂移 |
| `disOfferUserText` | `报价审核人` | `quote_review_by` | N |  |
| `dis_confirm_date` | `审核确认日期` | `dis_confirm_date` | T | 下划线裸列 |
| `discountAmount` | `折扣金额(元)` | `discount_amt` | N |  |
| `discount_amount` | `折扣金额(元)` | `discount_amt` | T | 下划线风格 |
| `dismantlingBaseInfoName` | `拆单基地` | `dismantling_base` | N |  |
| `distributorName` | `经销商名称` | `distributor_name` | M |  |
| `doorPanelOverdue` | `门板逾期` | — | X | NULL 占位列 |
| `drawingApprovalNotes` | `审图批复备注` | `drawing_approve_remark` | N |  |
| `drawingToSplitOrderDate` | `审图至拆单时长(秒)` | `drawing_to_split_seconds` | T | 建议换算小时 |
| `drawingType` | `审图类型` | `drawing_type` | N |  |
| `drawing_date` | `审图日期` | `drawing_date` | T | 下划线裸列 |
| `extRemark` | `备注` | `remark` | M | 与外备注归并；每表只留一个备注列 |
| `factoryAmount` | `工厂金额(元)` | `factory_amt` | N |  |
| `factory_settlement_amount` | `工厂结算金额(元)` | `factory_settlement_amt` | T | 下划线风格 |
| `feedbackCreatedBy` | `反馈创建人` | `feedback_created_by` | N |  |
| `feedbackCreatedDate` | `反馈创建日期` | `feedback_created_at` | N |  |
| `feedbackExplain` | `反馈说明` | `feedback_explain` | N |  |
| `feedbackType` | `反馈类型` | `feedback_type` | N |  |
| `financeDate` | `财务审核日期` | `finance_approve_date` | N |  |
| `financeToPlanApproveDate` | `财务至计划审核时长(秒)` | `finance_to_plan_seconds` | T | 建议换算小时 |
| `finance_date` | `财务审核日期` | `finance_approve_date` | T | 下划线裸列 |
| `fullDeliveryCycle` | `入库至发货间隔(天)` | `storage_to_delivery_days` | T | ABS 抹方向 |
| `fullDeliveryCycle1` | `全部发货日期` | `full_delivery_date` | T | 名实不符：叫周期实存日期 |
| `fullDeliveryDelayTime` | `发货延期天数` | `delivery_delay_days` | T | ABS 抹方向 |
| `fullDeliveryTime` | `全部发货日期` | `full_delivery_date` | M |  |
| `fullDeliveryTime1` | `全部发货日期` | `full_delivery_date` | T | 数字后缀，与 fullDeliveryTime 重复 |
| `fullStorageCycle1` | `入库日期` | `inbound_date` | T | 名实不符：叫周期实存日期 |
| `fullStorageTime` | `入库日期` | `inbound_date` | M | 与 actualDeliveryDate 同源，须定一个 |
| `fullStorageTime1` | `入库日期` | `inbound_date` | T | 数字后缀重复列 |
| `fullStorageTimeOld` | `原入库日期` | `original_inbound_date` | N | 历史对比用 |
| `goodsInvoicingAmount` | `货物开票金额(元)` | `goods_invoice_amt` | N |  |
| `hardware` | `五金` | — | X | NULL 占位列 |
| `haulCycle` | `运输周期(天)` | `haul_days` | N |  |
| `historyOrderCode` | `历史采购单号` | `history_po_no` | N |  |
| `inOutAreaTotal` | `进出面积合计(㎡)` | `in_out_total_area_sqm` | N |  |
| `inStorage` | `入库` | — | X | NULL 占位列 |
| `independentShipping` | `是否独立发货` | `is_independent_delivery` | M | Y/N 须转 是/否 |
| `inventoryTransferAmount` | `库存转移金额(元)` | `inventory_transfer_amt` | N |  |
| `inventoryTransferDate` | `库存转移日期` | `inventory_transfer_date` | N |  |
| `isDeliveryCode` | `是否独立发货` | `is_independent_delivery` | M | 与 independentShipping 归并 |
| `isExpedited` | `是否加急` | `is_urgent` | M | Y/N 须转 是/否 |
| `isNonStandard` | `是否非标` | `is_non_standard` | N |  |
| `isOutSour` | `是否外协` | `is_outsourced` | N | CASE 计算得出 |
| `kjlContractCount` | `酷家乐合同数` | `kjl_contract_cnt` | N |  |
| `kjlOrderCount` | `酷家乐订单数` | `kjl_order_cnt` | N |  |
| `lsStoreName` | `历史门店名称` | `history_store_name` | N |  |
| `materialName` | `SKU名称` | `sku_name` | M |  |
| `materialShortage` | `缺料` | — | X | NULL 占位列 |
| `noJudgmentOrderFlag` | `是否无责任判定` | `is_no_liability` | N | Y/N 须转 是/否 |
| `noMasterCount` | `无主单数(笔)` | `no_master_po_cnt` | N |  |
| `nodeOperator` | `节点处理人` | `node_operator` | N | CASE 返回用户ID，须换姓名 |
| `nodeTimeliness` | `节点时效` | `node_elapsed_hours` | T | CONCAT 成“3天5小时”文本，须拆数值 |
| `note` | `备注` | `remark` | M | 与 extRemark 争用 |
| `noteContent` | `备注内容` | `note_content` | N |  |
| `offerDate` | `报价日期` | `quote_date` | N | IFNULL 兜底两个源 |
| `offerToDisConfirmDate` | `报价至审核确认时长(秒)` | `quote_to_confirm_seconds` | T |  |
| `offerUserId` | `报价人ID` | `quote_by_id` | N |  |
| `officialContractNumber` | `销售合同号` | `sales_contract_no` | M |  |
| `officialContractNumberOld` | `原销售合同号` | `original_sales_contract_no` | N |  |
| `oneDistributorName` | `一级经销商名称` | `parent_distributor_name` | N |  |
| `oneReceivableAmount` | `一级应收金额(元)` | `receivable_l1_amt` | M |  |
| `one_receivable_amount` | `一级应收金额(元)` | `receivable_l1_amt` | T | 下划线风格 |
| `operateDesc` | `操作说明` | `operate_desc` | N |  |
| `orderCount` | `订单数` | `order_cnt` | M |  |
| `orderDate` | `接单至入库周期(天)` | `receive_to_storage_days` | T | ABS 且名实不符 |
| `orderNum23` | `上期订单数` | `prior_period_order_cnt` | T |  |
| `orderNum24` | `本期订单数` | `current_period_order_cnt` | T |  |
| `orderNumAll24` | `本期订单数合计` | `current_period_order_total_cnt` | T |  |
| `orderNumLs24` | `本期补录订单数` | `current_period_supplement_order_cnt` | T |  |
| `orderNumber` | `销售订单号` | `so_no` | M | 与 orderNo 归并 |
| `orderOrderAmount` | `改补单金额(元)` | `amend_order_amt` | N |  |
| `orderOrderCount` | `改补单数` | `amend_order_cnt` | M |  |
| `orderOrderInSubmitAreaCount` | `改补单已提交含面积单数(笔)` | `amend_submitted_in_area_po_cnt` | N |  |
| `orderOrderOutSubmitAreaCount` | `改补单已提交不含面积单数(笔)` | `amend_submitted_out_area_po_cnt` | N |  |
| `orderOrderSubmitAreaCount` | `改补单已提交平方数` | `amend_submitted_area_sqm` | N |  |
| `orderOrderSubmitCount` | `改补单已提交单数(笔)` | `amend_submitted_po_cnt` | N |  |
| `orderProcessFlag` | `订单处理标记` | `order_process_flag` | N |  |
| `orderProportion` | `订单数占比(%)` | `order_ratio` | T | CONCAT 拼 % |
| `orderPurDate` | `审批时间` | `approve_at` | T | 与 approvalTime 同源异名 |
| `orderReceivingTime` | `下单日期` | `order_date` | M | 字典“下单日期”归并接单日期 |
| `orderSonOrderSubmitCount` | `改补单已提交子订单数` | `amend_submitted_sub_order_cnt` | N |  |
| `orderStatus` | `订单状态` | `order_status` | N | 字典只有采购订单状态/订单关闭状态，此为新概念 |
| `orderTotalArea` | `下单平方数` | `order_area_sqm` | M |  |
| `orderType` | `订单类型` | `order_type` | M |  |
| `orderTypeCode` | `订单类型编码` | `order_type_code` | N | 编码与中文并用 |
| `order_total_area` | `下单平方数` | `order_area_sqm` | T | 下划线风格 |
| `originalOrderCount` | `正单订单数` | `original_order_cnt` | M |  |
| `originalOrderInSubmitAreaCount` | `正单已提交含面积单数(笔)` | `original_submitted_in_area_po_cnt` | N |  |
| `originalOrderOutSubmitAreaCount` | `正单已提交不含面积单数(笔)` | `original_submitted_out_area_po_cnt` | N |  |
| `originalOrderSubmitAmount` | `正单已提交金额(元)` | `original_submitted_amt` | N |  |
| `originalOrderSubmitAreaCount` | `正单已提交平方数` | `original_submitted_area_sqm` | N |  |
| `originalOrderSubmitCount` | `正单已提交单数(笔)` | `original_submitted_po_cnt` | N |  |
| `originalPrice` | `原价单价(元)` | `original_price` | N | 字典“单价(元)”不含原价口径 |
| `originalSonOrderSubmitCount` | `正单已提交子订单数` | `original_submitted_sub_order_cnt` | N |  |
| `otherOutboundAmount` | `其他出库金额(元)` | `other_outbound_amt` | N |  |
| `others` | `其他` | — | X | NULL 占位列 |
| `othersOutboundDate` | `其他出库日期` | `other_outbound_date` | N |  |
| `overtimeOrders` | `超时单数(笔)` | `overtime_po_cnt` | N |  |
| `paidOnlineAmount` | `线上支付金额(元)` | `paid_online_amt` | N |  |
| `paymentAmount` | `付款金额(元)` | `payment_amt` | N |  |
| `paymentDate` | `取数时间` | `extract_at` | N | now() 输出 |
| `planApproveDate` | `计划审核日期` | `plan_approve_date` | M |  |
| `planApprovePersonText` | `计划审核人` | `plan_approve_by` | N |  |
| `planArrivalDate` | `计划到货日期` | `plan_arrival_date` | N |  |
| `planDeliveryDate` | `计划交货日期` | `plan_delivery_date` | M | 一源为采购交期，须确认 |
| `planOrderReceiveDate` | `计划审核日期` | `plan_approve_date` | N | 来源为 base_confirm_date，口径待确认 |
| `planProductDate` | `计划生产日期` | `plan_product_date` | N |  |
| `planPurDeliveryDate` | `计划采购交期` | `plan_purchase_delivery_date` | N |  |
| `planStorageDate` | `计划入库日期` | `plan_inbound_date` | M |  |
| `plan_approve_date` | `计划审核日期` | `plan_approve_date` | T | 下划线裸列 |
| `plateQty` | `板材数量` | `plate_qty` | N |  |
| `processingDays` | `处理时长(天)` | `process_days` | N |  |
| `produceClassifyId` | `生产分类ID` | `produce_classify_id` | N |  |
| `productCategory` | `商品分类` | `category_l1` | M | COALESCE 跨层级，须按值拆分 |
| `productCategoryCode` | `商品分类编码` | `category_l1_code` | N |  |
| `product_category` | `品类` | `category_l2` | T | 与商品分类混用 |
| `productionBaseOld` | `原生产基地` | `original_base_name` | N |  |
| `productionClass` | `生产分类` | `production_class` | N |  |
| `productionId` | `生产基地ID` | `base_id` | N | 技术字段 |
| `productionType` | `生产类型` | `production_type` | N |  |
| `productionTypeName` | `生产类型名称` | `production_type_name` | N |  |
| `province` | `省份` | `province_name` | N | 字典“区域”是大区，省份为新概念 |
| `provinceAreaName` | `省份区域名` | `province_region_name` | N |  |
| `provinceName` | `省份` | `province_name` | N |  |
| `psnName` | `计划审核人` | `plan_approve_by` | N |  |
| `psnName1` | `拆单人` | `split_order_by` | T | 数字后缀区分两个人 |
| `puName` | `采购组织` | `purchase_org` | M | 来源为 pur_org_name |
| `purchaseArea` | `采购平方数` | `purchase_area_sqm` | M |  |
| `purchaseOrderId` | `采购订单ID` | `purchase_order_id` | N | 技术字段 |
| `purchaseOrderIdOld` | `原采购订单ID` | `original_purchase_order_id` | N |  |
| `purchaseQty` | `采购数量` | `purchase_qty` | M |  |
| `purchaseResp` | `采购责任人` | `purchase_resp` | N |  |
| `purchaserId` | `采购员ID` | `purchaser_id` | N | 报表应输出姓名 |
| `putShipmentsDate` | `全部发货日期` | `full_delivery_date` | M | 与 fullDeliveryTime 同源异名 |
| `putStorageDate` | `入库日期` | `inbound_date` | M | 与 fullStorageTime 同源异名 |
| `qty` | `数量` | `qty` | M |  |
| `quicklyRemark` | `加急备注` | `urgent_remark` | N | 与 remark 争用 |
| `quotationRemarks` | `报价备注` | `quote_remark` | N |  |
| `relationOrderCode` | `关联采购单号` | `related_po_no` | N |  |
| `remark` | `备注` | `remark` | M |  |
| `removeComplexUserText` | `复审待办处理人` | `pending_review_by` | N |  |
| `removeUserText` | `待办处理人` | `pending_by` | N |  |
| `reportMonth` | `统计期间` | `stat_period` | M | MONTH() 缺年份，须补 yyyy-mm |
| `salesChannel` | `下单渠道` | `order_channel` | M | 与 channelCode 归并 |
| `salesCompany` | `销售公司` | `sales_company` | N | 字典无，走新增 |
| `salesContractCode` | `销售合同号` | `sales_contract_no` | M |  |
| `salesOrderCode` | `销售订单号` | `so_no` | M |  |
| `salesOrderSource` | `订单来源` | `order_source` | M |  |
| `salesOutboundAmount` | `销售出库金额(元)` | `sales_outbound_amt` | N |  |
| `salesOutboundDate` | `销售出库日期` | `sales_outbound_date` | N |  |
| `salesPromotionName` | `促销活动名称` | `sales_promotion_name` | N |  |
| `sales_contract_id` | `销售合同ID` | `sales_contract_id` | T | 下划线风格，技术字段 |
| `scheduleConfirmBys` | `计划审核人` | `plan_approve_by` | N |  |
| `scheduleConfirmDate` | `计划审核日期` | `plan_approve_date` | M |  |
| `sectorDep` | — | — | X | 空字符串占位列 |
| `settlementPrice` | `单价(元)` | `unit_price` | M | 结算单价即交易单价 |
| `shippingFlagCode` | `是否独立发货` | `is_independent_delivery` | M |  |
| `signTime` | `签收时间` | `sign_at` | N |  |
| `singleDoorArea` | `单门板面积(㎡)` | `single_door_area_sqm` | N |  |
| `solidWood` | `实木` | — | X | NULL 占位列 |
| `spitBase` | `拆单基地` | `split_order_base_name` | T | 拼写错误：spit 应为 split |
| `spitBaseId` | `拆单基地ID` | `split_order_base_id` | T | 拼写错误 |
| `splitOrderApproverIds` | `拆单人` | `split_order_by` | M | 输出为ID，须换姓名 |
| `splitOrderDate` | `拆单日期` | `split_order_date` | N |  |
| `splitOrderToSplitComplexDate` | `拆单至审核时长(秒)` | `split_to_review_seconds` | T |  |
| `splitOrderUserId` | `拆单人ID` | `split_order_by_id` | N |  |
| `splitOrderUserText` | `拆单人` | `split_order_by` | N |  |
| `splitToComplexDate` | `拆单至审核时长(秒)` | `split_to_review_seconds` | T | 与 splitOrderToSplitComplexDate 重复 |
| `splitToOfferDate` | `拆单至报价时长(秒)` | `split_to_quote_seconds` | T |  |
| `split_complex_date` | `拆单审核日期` | `split_review_date` | T | 下划线裸列 |
| `split_order_date` | `拆单日期` | `split_order_date` | T | 下划线裸列 |
| `stageType` | `阶段类型` | `stage_type` | N |  |
| `stateSubsidyType` | `国补类型` | `state_subsidy_type` | N |  |
| `statusStopDays` | `状态停滞天数` | `status_stop_days` | N |  |
| `storeCode` | `专卖店编码` | `store_code` | N | 字典缺，须补 |
| `storeName` | `专卖店名称` | `store_name` | M |  |
| `storeStatus` | `门店状态` | `store_status` | N |  |
| `submitDate` | `提交日期` | `submit_date` | N |  |
| `submitToDrawingDate` | `提交至审图时长(秒)` | `submit_to_drawing_seconds` | T |  |
| `submitToNowDate` | `提交至当前时长(秒)` | `submit_to_now_seconds` | T | 随取数时点变化 |
| `submitToOfferDate` | `提交至报价时长(秒)` | `submit_to_quote_seconds` | T |  |
| `suborderOrderProportion` | `子订单数占比(%)` | `sub_order_ratio` | T | CONCAT 拼 % |
| `supplierCode` | `供应商编码` | `supplier_code` | M | 来源为 supplier_num |
| `supplierName` | `供应商名称` | `supplier_name` | M |  |
| `synStatus` | `同步状态` | `sync_status` | N |  |
| `totalArea23` | `上期平方数` | `prior_period_area_sqm` | T |  |
| `totalArea24` | `本期平方数` | `current_period_area_sqm` | T |  |
| `totalAreaAll24` | `本期平方数合计` | `current_period_area_total_sqm` | T |  |
| `totalAreaLs24` | `本期补录平方数` | `current_period_supplement_area_sqm` | T |  |
| `totalFactoryPenaltyAmount` | `工厂罚款合计(元)` | `factory_penalty_total_amt` | N |  |
| `totalOrders` | `订单数` | `order_cnt` | M |  |
| `totalSettlementAmount` | `结算金额(元)` | `settlement_amt` | N | 数量×单价 |
| `total_cost_discount_amount` | `成本折扣金额合计(元)` | `cost_discount_total_amt` | T | 下划线风格 |
| `total_factory_discount_amount` | `工厂折扣金额合计(元)` | `factory_discount_total_amt` | T | 下划线风格 |
| `total_sales_discount_amount` | `销售折扣金额合计(元)` | `sales_discount_total_amt` | T | 下划线风格 |
| `towingBill` | `延期天数` | `delay_days` | M | 与 daysDiff 同源 |
| `urgentFlag` | `是否加急` | `is_urgent` | M |  |
| `userName` | `用户名` | `user_name` | N |  |

## 六、使用方式

1. 改 SQL 前先在本表查出目标物理名，不要直译。
2. N 类（133 个）需先经业务确认口径，补入 `field-dictionary.md` 与 `physical-naming.md` 后再改代码。
3. T 类（68 个）不是改别名，是改口径，改完必须做前后对账（见 `sql-result-standard.md` 第七节）。
4. X 类（10 个）先与业务确认是废弃还是待补录，不要默认可用。
5. 本表随字典同步升版；新增别名时先跑 `check_sql.py --dump-aliases` 再补行。
