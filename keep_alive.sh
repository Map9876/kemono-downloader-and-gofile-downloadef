#!/bin/bash

# SSH工作空间连接管理器 - Bash版本
# 功能：自动建立并保持SSH连接到工作空间，支持定时重连和断线重连
#
# 使用方法：
#   在CNB云原生开发环境：
#     nohup ./keep_alive.sh --token YOUR_TOKEN &
#
#   在本地服务器或电脑：
#     nohup ./keep_alive.sh --token YOUR_TOKEN
#     （自动通过API获取最近运行的工作空间，无需手动指定 --repo）
#
#   如需手动指定仓库：
#     nohup ./keep_alive.sh --token YOUR_TOKEN --repo username/repo &
#
# 重连间隔说明：
#   - CNB在线IDE环境：自动检测并设置为10秒重连
#     原因：CNB网页保活机制较严格，5分钟重连会导致网页在后台被关闭
#           虽然官方文档说10分钟无操作关闭，但实测5分钟也无法保持
#
#   - 本地环境：自动检测并设置为300秒（5分钟）重连
#     可通过环境变量自定义：
#     export RECONNECT_INTERVAL=600  # 设置为10分钟
#
# 参数：
#   --token YOUR_TOKEN          必需：CNB API访问令牌
#   --repo username/repo        可选：仓库名（不提供则自动检测）

# 全局变量
SSH_PID=""
STOP_FLAG=false
CONFIG_FILE="config.json"
# 重连间隔设置：
# - 在CNB.cool云原生开发（在线VSCode网页）中：设置为10秒
#   测试发现如果设置5分钟一次，网页切换到后台会被保活机制自动杀掉
#   CNB文档说10分钟无操作会关闭网页，但实际测试5分钟重连也无法保持活跃
# - 在本地服务器或电脑运行：可以设置为5分钟（300秒）
RECONNECT_INTERVAL=10  # 默认10秒重连一次（适合CNB在线IDE环境）
TOKEN=""
REPO=""
BRANCH=""

# 信号处理器
signal_handler() {
    echo ""
    echo "收到退出信号，正在关闭SSH连接..."
    STOP_FLAG=true
    close_ssh_connection
    exit 0
}

# 设置信号处理
trap signal_handler SIGINT SIGTERM

# 通过API自动检测用户最近运行的工作空间（本地环境使用）
# 当没有CNB_REPO_SLUG环境变量时，说明不在CNB云原生开发环境中，
# 此时通过用户级token调用API获取所有运行中的工作空间，
# 取最近的一个，这样用户在本地电脑也能自动找到正在运行的云原生开发环境，
# 无需手动填写 组织名/仓库名
auto_detect_workspace_from_api() {
    local token="$1"
    local url="https://api.cnb.cool/workspace/list?page=1&pageSize=20&status=running"

    echo "正在通过API自动检测运行中的工作空间..." >&2
    local response=$(curl -s -X GET "$url" \
        -H "accept: application/json" \
        -H "Authorization: $token")

    if [ -z "$response" ]; then
        echo "API请求失败" >&2
        return 1
    fi

    # 检查是否有运行中的工作空间
    local total=$(echo "$response" | grep -oP '"total":\s*\K\d+' | head -1)
    if [ -z "$total" ] || [ "$total" = "0" ]; then
        echo "没有找到运行中的工作空间" >&2
        return 1
    fi

    # 提取第一条（最近的）工作空间的 slug 和 branch
    local slug=$(echo "$response" | grep -oP '"slug":\s*"\K[^"]+' | head -1)
    local branch=$(echo "$response" | grep -oP '"branch":\s*"\K[^"]+' | head -1)

    if [ -z "$slug" ]; then
        echo "无法从API响应中提取仓库信息" >&2
        return 1
    fi

    echo "自动检测到最近运行的工作空间: $slug (分支: $branch)" >&2
    # 返回格式: slug|branch
    echo "${slug}|${branch}"
}

# 获取仓库名
get_repository_name() {
    local repo_arg="$1"
    local token="$2"

    # 如果提供了参数，直接使用
    if [ -n "$repo_arg" ]; then
        echo "$repo_arg"
        return
    fi

    # 优先使用CNB_REPO_SLUG环境变量（CNB云原生开发环境自带）
    if [ -n "$CNB_REPO_SLUG" ]; then
        echo "$CNB_REPO_SLUG"
        return
    fi

    # 否则从git remote获取
    local git_remote
    git_remote=$(git remote -v 2>/dev/null | grep "origin" | head -1)

    if [ -n "$git_remote" ]; then
        # 解析仓库名
        local repo_name=$(echo "$git_remote" | sed -n 's/origin.*https\?:\/\/[^/]*\/\([^/]*\/[^.]*\).*/\1/p')
        if [ -n "$repo_name" ]; then
            echo "$repo_name"
            return
        fi
    fi

    echo ""
}

# 获取工作空间列表
get_workspace_list() {
    local repository_name="$1"
    local token="$2"
    local branch="$3"
    local url="https://api.cnb.cool/workspace/list?page=1&pageSize=20&slug=${repository_name}&status=running"

    # 如果指定了分支，添加branch参数
    if [ -n "$branch" ]; then
        url="${url}&branch=${branch}"
    fi

    local response=$(curl -s -X GET "$url" \
        -H "accept: application/json" \
        -H "Authorization: $token")

    echo "$response"
}

# 获取工作空间详情
get_workspace_detail() {
    local sn="$1"
    local repository_name="$2"
    local token="$3"
    local url="https://api.cnb.cool/${repository_name}/-/workspace/detail/${sn}"

    local response=$(curl -s -X GET "$url" \
        -H "accept: application/json" \
        -H "Authorization: $token")

    echo "$response"
}

# 更新config.json文件
update_config_json() {
    local ssh_command="$1"

    local config_json="{}"

    # 如果文件存在，读取现有内容
    if [ -f "$CONFIG_FILE" ]; then
        config_json=$(cat "$CONFIG_FILE" 2>/dev/null)
        if [ $? -ne 0 ]; then
            echo "config.json文件格式错误，将创建新的配置文件"
            config_json="{}"
        fi
    fi

    # 构建新的JSON (简单替换)
    if echo "$config_json" | grep -q "ssh_command"; then
        # 替换现有的ssh_command
        config_json=$(echo "$config_json" | sed "s/\"ssh_command\": \"[^\"]*\"/\"ssh_command\": \"$ssh_command\"/")
    else
        # 添加新的ssh_command
        config_json=$(echo "$config_json" | sed "s/{/{\"ssh_command\": \"$ssh_command\", /")
    fi

    echo "$config_json" > "$CONFIG_FILE"
    echo "已成功更新config.json，添加SSH命令: $ssh_command"
}

# 从config.json中获取SSH命令
get_ssh_command_from_config() {
    if [ ! -f "$CONFIG_FILE" ]; then
        echo "config.json文件不存在"
        return 1
    fi

    local ssh_command=$(grep -oP '"ssh_command":\s*"\K[^"]*' "$CONFIG_FILE" 2>/dev/null)
    if [ -n "$ssh_command" ]; then
        echo "$ssh_command"
        return 0
    else
        echo "config.json中未找到ssh_command字段"
        return 1
    fi
}

# 执行SSH命令
execute_ssh_command() {
    local ssh_command="$1"

    echo "正在执行SSH命令: $ssh_command"

    # 在后台执行SSH命令，添加StrictHostKeyChecking选项和-N选项（不执行远程命令）
    # 将ssh命令中的"ssh"替换为"ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -N"
    local full_command=$(echo "$ssh_command" | sed 's/^ssh /ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=\/dev\/null -N /')
    eval $full_command &
    SSH_PID=$!

    # 等待一段时间检查连接状态
    sleep 3

    if ps -p $SSH_PID > /dev/null 2>&1; then
        echo "SSH连接已建立 (PID: $SSH_PID)"
        return 0
    else
        echo "SSH连接失败"
        return 1
    fi
}

# 关闭SSH连接
close_ssh_connection() {
    if [ -n "$SSH_PID" ]; then
        echo "正在关闭SSH连接 (PID: $SSH_PID)..."
        kill $SSH_PID 2>/dev/null
        wait $SSH_PID 2>/dev/null
        echo "SSH连接已关闭"
        SSH_PID=""
    fi
}

# 检查SSH进程状态
check_connection_status() {
    if [ -n "$SSH_PID" ]; then
        ps -p $SSH_PID > /dev/null 2>&1
        return $?
    fi
    return 1
}

# SSH连接管理器
ssh_connection_manager() {
    local last_connect_time=$(date +%s)
    local connection_active=true

    while [ "$STOP_FLAG" = false ]; do
        local current_time=$(date +%s)
        local elapsed=$((current_time - last_connect_time))

        # 检查是否需要重连
        if [ $elapsed -ge $RECONNECT_INTERVAL ]; then
            echo ""
            echo "[$(date '+%Y-%m-%d %H:%M:%S')] 执行定时重连..."

            # 关闭现有连接
            close_ssh_connection

            # 获取最新的SSH命令
            local ssh_command
            ssh_command=$(get_ssh_command_from_config)

            if [ $? -eq 0 ] && [ -n "$ssh_command" ]; then
                # 建立新连接
                if execute_ssh_command "$ssh_command"; then
                    last_connect_time=$current_time
                    connection_active=true
                    local next_connect_time=$((current_time + RECONNECT_INTERVAL))
                    echo "重连成功，下次重连时间: $(date -d @$next_connect_time '+%Y-%m-%d %H:%M:%S')"
                else
                    echo "重连失败，将在下次循环中重试"
                    connection_active=false
                fi
            else
                echo "无法获取SSH命令，将在下次循环中重试"
                connection_active=false
            fi
        fi

        # 检查SSH进程是否还在运行
        if [ "$connection_active" = true ]; then
            if ! check_connection_status; then
                echo "SSH连接已断开，准备重连..."
                connection_active=false
                last_connect_time=0  # 立即重连
            fi
        fi

        # 等待一段时间再检查
        sleep 5
    done
}

# 主函数
main() {
    # 解析命令行参数
    while [[ $# -gt 0 ]]; do
        case $1 in
            --token)
                TOKEN="$2"
                shift 2
                ;;
            --repo)
                REPO="$2"
                shift 2
                ;;
            --branch)
                BRANCH="$2"
                shift 2
                ;;
            *)
                echo "未知参数: $1"
                exit 1
                ;;
        esac
    done

    # 检查必需参数
    if [ -z "$TOKEN" ]; then
        echo "错误: --token 参数是必需的"
        echo "使用方法: $0 --token YOUR_TOKEN [--repo username/repo] [--branch branch_name]"
        exit 1
    fi

    # 自动检测运行环境并设置合适的重连间隔
    # CNB.cool云原生开发环境特征：
    # - 存在 CNB_REPO_SLUG 环境变量
    # - git remote URL包含 cnb.cool
    local is_cnb_environment=false

    if [ -n "$CNB_REPO_SLUG" ]; then
        is_cnb_environment=true
    else
        local git_remote_url=$(git remote get-url origin 2>/dev/null)
        if echo "$git_remote_url" | grep -q "cnb.cool"; then
            is_cnb_environment=true
        fi
    fi

    # 根据环境设置重连间隔
    if [ "$is_cnb_environment" = true ]; then
        RECONNECT_INTERVAL=10  # CNB在线IDE：10秒重连一次，避免网页被保活机制杀掉
        echo "检测到CNB云原生开发环境，重连间隔设置为10秒"
    else
        # 本地环境：可以设置更长的间隔
        # 用户也可以通过环境变量 RECONNECT_INTERVAL 覆盖默认值
        if [ -z "$RECONNECT_INTERVAL_OVERRIDE" ]; then
            RECONNECT_INTERVAL=300  # 本地环境默认5分钟重连一次
            echo "检测到本地环境，重连间隔设置为300秒（5分钟）"
        else
            RECONNECT_INTERVAL=$RECONNECT_INTERVAL_OVERRIDE
            echo "使用自定义重连间隔: ${RECONNECT_INTERVAL}秒"
        fi
    fi

    echo "============================================================"
    echo "SSH工作空间连接管理器"
    echo "============================================================"

    # 获取仓库名和分支
    REPOSITORY_NAME=$(get_repository_name "$REPO" "$TOKEN")

    # 如果没有通过参数或环境变量获取到仓库名，尝试通过API自动检测
    if [ -z "$REPOSITORY_NAME" ]; then
        echo "未检测到CNB_REPO_SLUG环境变量，判断为本地电脑命令行环境"
        echo "正在通过API自动获取最近运行的工作空间..."

        local api_result=$(auto_detect_workspace_from_api "$TOKEN")
        if [ $? -eq 0 ] && [ -n "$api_result" ]; then
            # 解析返回的 slug|branch
            REPOSITORY_NAME=$(echo "$api_result" | cut -d'|' -f1)
            local auto_branch=$(echo "$api_result" | cut -d'|' -f2)

            # 如果用户没有手动指定分支，使用API检测到的分支
            if [ -z "$BRANCH" ] && [ -n "$auto_branch" ]; then
                BRANCH="$auto_branch"
                echo "自动检测到分支: $BRANCH"
            fi
        else
            echo "错误: 无法自动检测工作空间"
            echo "请检查token是否有效，或使用 --repo 参数指定仓库名"
            echo "使用方法: $0 --token YOUR_TOKEN --repo username/repo"
            exit 1
        fi
    else
        # 检测分支
        if [ -z "$BRANCH" ]; then
            # 优先使用CNB_BRANCH环境变量
            if [ -n "$CNB_BRANCH" ]; then
                BRANCH="$CNB_BRANCH"
                echo "使用CNB_BRANCH环境变量获取分支: $BRANCH"
            else
                # 尝试从git获取当前分支
                local git_branch=$(git branch --show-current 2>/dev/null)
                if [ -z "$git_branch" ]; then
                    git_branch=$(git rev-parse --abbrev-ref HEAD 2>/dev/null)
                fi
                if [ -n "$git_branch" ]; then
                    BRANCH="$git_branch"
                    echo "使用git获取分支: $BRANCH"
                fi
            fi
        fi
    fi

    echo "最终使用的仓库名: $REPOSITORY_NAME"
    echo "最终使用的分支: ${BRANCH:-所有分支}"

    echo "开始获取工作空间信息..."

    # 获取工作空间列表
    WORKSPACE_LIST=$(get_workspace_list "$REPOSITORY_NAME" "$TOKEN" "$BRANCH")
    if [ $? -ne 0 ] || [ -z "$WORKSPACE_LIST" ]; then
        echo "无法获取工作空间列表"
        exit 1
    fi

    # 检查返回的工作空间数量
    local ws_total=$(echo "$WORKSPACE_LIST" | grep -oP '"total":\s*\K\d+' | head -1)

    # 如果指定了分支但没找到工作空间，尝试不指定分支重试
    if [ -n "$BRANCH" ] && [ -z "$ws_total" -o "$ws_total" = "0" ]; then
        echo "在分支 '$BRANCH' 下未找到运行中的工作空间，尝试查询所有分支..."
        WORKSPACE_LIST=$(get_workspace_list "$REPOSITORY_NAME" "$TOKEN" "")
        ws_total=$(echo "$WORKSPACE_LIST" | grep -oP '"total":\s*\K\d+' | head -1)
    fi

    if [ -z "$ws_total" ] || [ "$ws_total" = "0" ]; then
        echo "工作空间列表为空，没有运行中的工作空间"
        echo "API响应: $WORKSPACE_LIST"
        exit 1
    fi

    echo "工作空间列表获取成功（共 $ws_total 个运行中）"

    # 提取sn值 (使用jq或简单的grep/awk)
    local sn=$(echo "$WORKSPACE_LIST" | grep -oP '"sn":\s*"\K[^"]+' | head -1)
    if [ -z "$sn" ]; then
        echo "工作空间列表为空或无法提取sn值"
        echo "API响应: $WORKSPACE_LIST"
        exit 1
    fi
    echo "提取到sn值: $sn"

    # 获取工作空间详情
    WORKSPACE_DETAIL=$(get_workspace_detail "$sn" "$REPOSITORY_NAME" "$TOKEN")
    if [ $? -ne 0 ] || [ -z "$WORKSPACE_DETAIL" ]; then
        echo "无法获取工作空间详情"
        exit 1
    fi
    echo "工作空间详情获取成功"

    # 提取SSH命令
    local ssh_command=$(echo "$WORKSPACE_DETAIL" | grep -oP '"ssh":\s*"\K[^"]*' | head -1)
    if [ -z "$ssh_command" ]; then
        echo "未找到SSH信息"
        exit 1
    fi
    echo "提取到SSH命令: $ssh_command"

    # 更新config.json
    update_config_json "$ssh_command"

    echo ""
    echo "============================================================"
    echo "SSH信息获取完成，正在建立连接..."
    echo "============================================================"

    # 直接建立SSH连接
    if execute_ssh_command "$ssh_command"; then
        echo "初始SSH连接成功，启动自动重连管理器..."
        echo "============================================================"

        # 启动SSH连接管理器（在后台运行）
        ssh_connection_manager

    else
        echo "SSH连接失败"
        exit 1
    fi
}

# 执行主函数
main "$@"
